"""Deterministic single-writer market-making research simulator."""
from __future__ import annotations
from collections import deque
from dataclasses import dataclass, field
from decimal import Decimal
from enum import Enum
import heapq, random, statistics, time

ZERO=Decimal("0")
def _sharpe_from_equity(account_equity):
    """Return unannualized Sharpe only when every observed account equity is positive."""
    if any(value <= ZERO for value in account_equity):
        return ZERO,"nonpositive_equity",0,len(account_equity)-1
    returns=[(new-old)/old for old,new in zip(account_equity,account_equity[1:])]
    if len(returns)<2:return ZERO,"insufficient_positive_equity_returns",len(returns),0
    deviation=statistics.pstdev(returns)
    if deviation==0:return ZERO,"zero_variance_positive_equity_returns",len(returns),0
    return Decimal(str(statistics.mean(returns)/deviation)),"ok",len(returns),0
class Side(str,Enum): BUY="BUY"; SELL="SELL"
class State(str,Enum): NEW="NEW"; ACK="ACKNOWLEDGED"; PARTIAL="PARTIALLY_FILLED"; FILLED="FILLED"; CANCELLED="CANCELLED"; REJECTED="REJECTED"
@dataclass(order=True,frozen=True)
class Event:
    timestamp:int; sequence:int; kind:str=field(compare=False); payload:tuple=field(compare=False,default=())
@dataclass
class Order:
    id:str; side:Side; price:int; quantity:int; owner:str="mm"; remaining:int=0; state:State=State.NEW
    def __post_init__(self):
        if self.price<=0 or self.quantity<=0: raise ValueError("price and quantity must be positive")
        self.remaining=self.quantity if not self.remaining else self.remaining
@dataclass
class Config:
    seed:int=7; tick:int=1; max_inventory:int=30; max_order_qty:int=8; max_notional:int=5000; fee_bps:int=2
    base_half_spread:int=2; inventory_skew:Decimal=Decimal(".08"); toxicity_withdraw:Decimal=Decimal(".78"); stale_after:int=8; volatility_limit:Decimal=Decimal("8"); markout_horizons:tuple=(5,10); starting_capital:Decimal=Decimal("10000"); markout_scale_ticks:Decimal=Decimal("5")

class OrderBook:
    """Price-time book; monotonic arrival sequences break same-price ties."""
    def __init__(self): self.orders={}; self.bids=[]; self.asks=[]; self.arrival={}; self._sequence=0
    def _active(self,oid):
        o=self.orders[oid]; return o.state in (State.ACK,State.PARTIAL) and o.remaining>0
    def _prune(self):
        """Remove cancelled/filled IDs before every price-sensitive operation."""
        self.bids=[x for x in self.bids if self._active(x)]; self.asks=[x for x in self.asks if self._active(x)]
    def _sort(self):
        self._prune()
        self.bids.sort(key=lambda x:(-self.orders[x].price,self.arrival[x])); self.asks.sort(key=lambda x:(self.orders[x].price,self.arrival[x]))
    def best(self,side):
        self._sort(); xs=self.bids if side==Side.BUY else self.asks; return self.orders[xs[0]].price if xs else None
    def add(self,o):
        if o.id in self.orders:return []
        self._sequence+=1; self.arrival[o.id]=self._sequence; o.state=State.ACK; self.orders[o.id]=o; (self.bids if o.side==Side.BUY else self.asks).append(o.id); return self.match()
    def cancel(self,oid):
        o=self.orders.get(oid)
        if not o or o.state not in (State.ACK,State.PARTIAL):return False
        o.state=State.CANCELLED; return True
    def match(self):
        fills=[]; self._sort()
        while self.bids and self.asks:
            b,a=self.orders[self.bids[0]],self.orders[self.asks[0]]
            if b.price<a.price:break
            q=min(b.remaining,a.remaining); p=b.price if self.arrival[b.id]<self.arrival[a.id] else a.price
            for o in (b,a):o.remaining-=q; o.state=State.FILLED if o.remaining==0 else State.PARTIAL
            fills.append((b.id,a.id,q,p)); self._prune()
        return fills
    def depth(self,side):self._prune();return sum(self.orders[x].remaining for x in (self.bids if side==Side.BUY else self.asks))
    def valid(self):
        b,a=self.best(Side.BUY),self.best(Side.SELL); return b is None or a is None or b<a

@dataclass
class Portfolio:
    """Average-cost accounting. Fees are separate and subtracted exactly once from net P&L."""
    cash:Decimal=ZERO; inventory:int=0; average_cost:Decimal=ZERO; realized:Decimal=ZERO; fees:Decimal=ZERO; applied:set=field(default_factory=set)
    def fill(self,fill_id,side,quantity,price,fee_bps):
        if fill_id in self.applied:return False
        self.applied.add(fill_id); px,qty=Decimal(price),Decimal(quantity); fee=px*qty*Decimal(fee_bps)/Decimal(10000); signed=quantity if side==Side.BUY else -quantity; old=self.inventory
        self.cash+=(-px*qty if side==Side.BUY else px*qty)-fee; self.fees+=fee
        if old==0 or (old>0)==(signed>0): self.average_cost=(self.average_cost*Decimal(abs(old))+px*qty)/Decimal(abs(old)+quantity)
        else:
            close=min(abs(old),quantity); self.realized+=(px-self.average_cost)*Decimal(close)*(1 if old>0 else -1)
            if quantity>abs(old):self.average_cost=px
            elif quantity==abs(old):self.average_cost=ZERO
        self.inventory+=signed; return True
    def mark(self,mid):
        # Derive from the cash ledger so recurring average-cost fractions reconcile exactly.
        net=self.cash+Decimal(self.inventory*mid); gross=net+self.fees; unrealized=gross-self.realized
        return gross,unrealized,net

class RiskManager:
    def __init__(self,cfg):self.cfg=cfg; self.kill=False
    def check(self,o,p,mid,market_age,volatility,reserved):
        if self.kill or market_age>self.cfg.stale_after or volatility>self.cfg.volatility_limit or o.quantity>self.cfg.max_order_qty:return False
        projected=p.inventory+reserved+(o.quantity if o.side==Side.BUY else -o.quantity)
        # Reserve against the order's executable price, not a potentially stale midpoint.
        return abs(projected)<=self.cfg.max_inventory and abs(projected*o.price)<=self.cfg.max_notional

class Toxicity:
    """Causal score from aggressive trade flow, liquidity, volatility, and prior adverse markouts."""
    def __init__(self,markout_scale_ticks=Decimal("5")):self.flow=deque(maxlen=20); self.bad_markouts=deque(maxlen=20); self.markout_scale_ticks=markout_scale_ticks
    def observe_trade(self,signed_quantity):self.flow.append(signed_quantity)
    def observe_markout(self,markout):self.bad_markouts.append(max(ZERO,-markout))
    def score(self,imbalance,volatility):
        flow=Decimal(abs(sum(self.flow)))/Decimal(max(1,sum(abs(x) for x in self.flow)))
        # Each 5/10-event observation is a per-lot markout.  Its mean adverse move is normalized by a configurable five-tick scale.
        adverse=min(Decimal(1),sum(self.bad_markouts,ZERO)/Decimal(max(1,len(self.bad_markouts)))/self.markout_scale_ticks)
        return min(Decimal(1),Decimal(".50")*flow+Decimal(".20")*abs(imbalance)+Decimal(".15")*min(Decimal(1),volatility/Decimal(5))+Decimal(".15")*adverse)

class Strategy:
    def __init__(self,cfg,toxic=True,inventory=True):self.cfg=cfg;self.toxic=toxic;self.inventory=inventory
    def quotes(self,mid,imbalance,volatility,toxicity,portfolio):
        score=toxicity if self.toxic else ZERO
        if score>=self.cfg.toxicity_withdraw:return []
        fair=Decimal(mid)+imbalance-(Decimal(portfolio.inventory)*self.cfg.inventory_skew if self.inventory else ZERO); half=Decimal(self.cfg.base_half_spread)+volatility/2+score*4; qty=max(1,min(self.cfg.max_order_qty,int(Decimal(4)*(1-score))))
        bid=max(self.cfg.tick,int(fair-half)); return [(Side.BUY,bid,qty),(Side.SELL,max(bid+self.cfg.tick,int(fair+half+Decimal(".999"))),qty)]
@dataclass
class FillRecord:
    side:Side; quantity:int; midpoint:int; event_index:int; pending:set

class Simulation:
    def __init__(self,cfg=None,strategy=None):
        self.cfg=cfg or Config();self.rng=random.Random(self.cfg.seed);self.book=OrderBook();self.portfolio=Portfolio();self.risk=RiskManager(self.cfg);self.tox=Toxicity(self.cfg.markout_scale_ticks);self.strategy=strategy or Strategy(self.cfg)
        self.events=[];self.seq=0;self.now=0;self.event_index=0;self.mid=100;self.last_market_timestamp=0;self.mids=deque([100],maxlen=15);self.orders={};self.rejections=0;self.quote_attempts=0;self.quote_orders_submitted=0;self.quote_quantity_submitted=0;self.quote_quantity_filled=0;self.quotes=0;self.mm_fills=0;self.fills=0;self.traded_quantity=0;self.spread_capture=ZERO;self.adverse_cost=ZERO;self.markouts_evaluated=0;self.fill_records=[];self.equity=[];self.quoted_ticks=0;self.market_ticks=0
    def emit(self,timestamp,kind,*payload):self.seq+=1;heapq.heappush(self.events,Event(timestamp,self.seq,kind,payload))
    def _vol(self):return Decimal(str(statistics.pstdev(self.mids))) if len(self.mids)>1 else ZERO
    def _active_mm(self):return any(o.owner=="mm" and o.state in (State.ACK,State.PARTIAL) for o in self.orders.values())
    def _evaluate_markouts(self):
        for r in self.fill_records:
            due={h for h in r.pending if self.event_index>=r.event_index+h}
            for _ in due:
                markout=(Decimal(self.mid-r.midpoint) if r.side==Side.BUY else Decimal(r.midpoint-self.mid))*Decimal(r.quantity);self.tox.observe_markout(markout/Decimal(r.quantity));self.adverse_cost+=max(ZERO,-markout);self.markouts_evaluated+=1
            r.pending-=due
    def _submit(self,side,price,quantity,owner="mm"):
        oid=f"{owner}-{self.seq}-{len(self.orders)}";o=Order(oid,side,price,quantity,owner);reserved=sum((x.remaining if side==Side.BUY else -x.remaining) for x in self.orders.values() if x.owner=="mm" and x.side==side and x.state in (State.ACK,State.PARTIAL))
        if owner=="mm" and not self.risk.check(o,self.portfolio,self.mid,self.now-self.last_market_timestamp,self._vol(),reserved):o.state=State.REJECTED;self.orders[oid]=o;self.rejections+=1;return False
        self.orders[oid]=o
        if owner=="mm":self.quote_orders_submitted+=1;self.quote_quantity_submitted+=quantity;self.quotes=self.quote_orders_submitted
        for b,a,q,p in self.book.add(o):self._fill(b,Side.BUY,q,p);self._fill(a,Side.SELL,q,p)
        return True
    def _fill(self,oid,side,q,p):
        o=self.orders[oid];fid=f"{oid}:{o.quantity-o.remaining}:{q}"
        if o.owner!="mm" or not self.portfolio.fill(fid,side,q,p,self.cfg.fee_bps):return
        self.mm_fills+=1;self.fills+=1;self.quote_quantity_filled+=q;self.traded_quantity+=q;self.spread_capture+=(Decimal(self.mid-p) if side==Side.BUY else Decimal(p-self.mid))*Decimal(q);self.fill_records.append(FillRecord(side,q,self.mid,self.event_index,set(self.cfg.markout_horizons)))
    def _quote(self):
        for oid,o in list(self.orders.items()):
            if o.owner=="mm":self.book.cancel(oid)
        denom=max(1,self.book.depth(Side.BUY)+self.book.depth(Side.SELL));imb=Decimal(self.book.depth(Side.BUY)-self.book.depth(Side.SELL))/Decimal(denom);score=self.tox.score(imb,self._vol())
        for side,p,q in self.strategy.quotes(self.mid,imb,self._vol(),score,self.portfolio):self.quote_attempts+=1;self._submit(side,p,q)
    def _scenario(self,scenario,n):
        params={"normal":(2,.5),"high_volatility":(6,.5),"low_liquidity":(3,.5),"jump":(2,.5),"informed":(3,.5),"one_sided":(2,.78),"adversarial":(4,.5),"delayed":(3,.5),"high_rate":(2,.5)};vol,bias=params[scenario];moves=[self.rng.randint(-vol,vol) for _ in range(n+1)]
        if scenario=="jump":moves[n//2]=20
        for i in range(n):
            if scenario!="delayed" or i%6==0:self.emit(i,"market",moves[i])
            if i%3==0:self.emit(i,"quote")
            if self.rng.random()<.60:
                sign=(1 if moves[i+1]>=0 else -1) if scenario in ("informed","adversarial") else (1 if self.rng.random()<bias else -1);self.emit(i,"take",sign,self.rng.randint(1,12 if scenario=="low_liquidity" else 5))
            if scenario=="adversarial" and i%11==0:self.emit(i,"spoof",1 if moves[i+1]>=0 else -1)
    def _run_queued(self,scenario):
        started=time.perf_counter()
        while self.events:
            e=heapq.heappop(self.events);self.now=e.timestamp;self.event_index+=1
            if e.kind=="market":self.mid=max(self.cfg.tick,self.mid+e.payload[0]);self.mids.append(self.mid);self.last_market_timestamp=self.now;self.market_ticks+=1;self.quoted_ticks+=int(self._active_mm())
            elif e.kind=="quote":self._quote()
            elif e.kind=="take":
                sign,q=e.payload;self.tox.observe_trade(sign*q);self._submit(Side.BUY if sign>0 else Side.SELL,max(self.cfg.tick,self.mid+(50 if sign>0 else -50)),q,"taker")
            else:
                sign=e.payload[0];before=set(self.orders);self._submit(Side.BUY if sign>0 else Side.SELL,max(self.cfg.tick,self.mid+(-1 if sign>0 else 1)),self.cfg.max_order_qty,"spoof")
                for oid in set(self.orders)-before:self.book.cancel(oid)
            self._evaluate_markouts();self.equity.append(self.portfolio.mark(self.mid)[2])
        self.runtime_seconds=time.perf_counter()-started;return self.result(scenario)
    def run(self,scenario="normal",n=300):
        if scenario not in {"normal","high_volatility","low_liquidity","jump","informed","one_sided","adversarial","delayed","high_rate"}:raise ValueError("unknown scenario")
        self._scenario(scenario,n);return self._run_queued(scenario)
    def run_events(self,records,scenario="sample"):
        """Run a validated, version-controlled event fixture without generating randomness."""
        from .adapter import validate_event
        seen=set()
        for record in records:
            timestamp,kind,payload=validate_event(record,seen);self.emit(timestamp,kind,*payload)
        return self._run_queued(scenario)
    def result(self,scenario):
        gross,unrealized,net=self.portfolio.mark(self.mid);account_equity=[self.cfg.starting_capital]+[self.cfg.starting_capital+x for x in self.equity];peak=account_equity[0];dd=ZERO
        for value in account_equity:peak=max(peak,value);dd=max(dd,peak-value)
        sharpe,sharpe_status,sharpe_observations,sharpe_skipped=_sharpe_from_equity(account_equity)
        filled_orders=sum(1 for o in self.orders.values() if o.owner=="mm" and o.state in (State.PARTIAL,State.FILLED))
        runtime=getattr(self,"runtime_seconds",0.0)
        return {"scenario":scenario,"seed":self.cfg.seed,"starting_capital":str(self.cfg.starting_capital),"gross_pnl":str(gross),"net_pnl":str(net),"realized_pnl":str(self.portfolio.realized),"unrealized_pnl":str(unrealized),"inventory":self.portfolio.inventory,"inventory_value":str(Decimal(self.portfolio.inventory*self.mid)),"fees":str(self.portfolio.fees),"spread_capture":str(self.spread_capture),"adverse_selection_cost":str(self.adverse_cost),"markouts_evaluated":self.markouts_evaluated,"markouts_pending_or_unavailable":sum(len(x.pending) for x in self.fill_records),"trade_count":self.mm_fills,"traded_quantity":self.traded_quantity,"quote_orders_attempted":self.quote_attempts,"quote_orders_submitted":self.quote_orders_submitted,"quote_orders_filled":filled_orders,"quote_quantity_submitted":self.quote_quantity_submitted,"quote_quantity_filled":self.quote_quantity_filled,"order_fill_rate":filled_orders/max(1,self.quote_orders_submitted),"quantity_fill_rate":self.quote_quantity_filled/max(1,self.quote_quantity_submitted),"quote_uptime":self.quoted_ticks/max(1,self.market_ticks),"rejection_rate":self.rejections/max(1,self.quote_attempts),"max_drawdown":str(dd),"sharpe_per_event":str(sharpe),"sharpe_status":sharpe_status,"sharpe_observations":sharpe_observations,"sharpe_skipped_periods":sharpe_skipped,"account_equity_nonpositive":any(value<=ZERO for value in account_equity),"toxicity":str(self.tox.score(ZERO,self._vol())),"runtime_seconds":runtime,"events_per_second":self.event_index/max(runtime,1e-9),"book_valid":self.book.valid()}
def benchmark(seeds,scenario="adversarial",n=500):
    rows=[]
    for name,toxic,inventory in [("fixed_spread",False,False),("inventory_aware",False,True),("toxicity_aware",True,True)]:
        started=time.perf_counter();rs=[]
        for seed in seeds:
            cfg=Config(seed=seed);rs.append(Simulation(cfg,Strategy(cfg,toxic,inventory)).run(scenario,n))
        pnl=[Decimal(x["net_pnl"]) for x in rs];rows.append({"strategy":name,"samples":len(rs),"mean_net_pnl":str(statistics.mean(pnl)),"median_net_pnl":str(statistics.median(pnl)),"min_net_pnl":str(min(pnl)),"max_net_pnl":str(max(pnl)),"std_net_pnl":str(statistics.pstdev(pnl)),"mean_max_drawdown":str(statistics.mean(Decimal(x["max_drawdown"]) for x in rs)),"mean_order_fill_rate":statistics.mean(x["order_fill_rate"] for x in rs),"mean_quantity_fill_rate":statistics.mean(x["quantity_fill_rate"] for x in rs),"mean_trade_count":statistics.mean(x["trade_count"] for x in rs),"mean_adverse_selection_cost":str(statistics.mean(Decimal(x["adverse_selection_cost"]) for x in rs)),"seconds":time.perf_counter()-started,"events_per_second":statistics.mean(x["events_per_second"] for x in rs)})
    return rows
