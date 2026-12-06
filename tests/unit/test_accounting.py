from decimal import Decimal
from market_maker.core import Config, Portfolio, Side, Simulation, Strategy, ZERO, _sharpe_from_equity

def test_average_cost_realized_unrealized_and_fee_reconciliation():
    p=Portfolio(); p.fill("b1",Side.BUY,10,100,10); p.fill("s1",Side.SELL,4,110,10)
    gross,unrealized,net=p.mark(105)
    assert p.inventory==6 and p.average_cost==Decimal("100") and p.realized==Decimal("40")
    assert unrealized==Decimal("30") and gross==Decimal("70") and p.fees==Decimal("1.44") and net==Decimal("68.56")
    assert p.cash+Decimal(p.inventory*105)==net

def test_short_close_reversal_and_duplicate_fill_are_safe():
    p=Portfolio(); assert p.fill("s",Side.SELL,5,100,0); assert p.fill("b",Side.BUY,7,90,0)
    assert p.inventory==2 and p.average_cost==Decimal("90") and p.realized==Decimal("50")
    snapshot=(p.cash,p.inventory,p.realized,p.fees); assert not p.fill("b",Side.BUY,7,90,0); assert snapshot==(p.cash,p.inventory,p.realized,p.fees)

def test_signed_execution_edge_and_markout_are_not_absolute():
    s=Simulation(Config(markout_horizons=(1,))); s.mid=100; s._submit(Side.BUY,110,1); s._submit(Side.SELL,90,1,"taker")
    assert s.spread_capture==Decimal("-10")
    s.event_index+=1; s.mid=90; s._evaluate_markouts()
    assert s.adverse_cost==Decimal("10") and s.markouts_evaluated==1

def test_toxicity_uses_aggressive_flow_not_price_changes_and_recovers():
    s=Simulation(); initial=s.tox.score(Decimal("0"),Decimal("0")); s.mid=200
    assert s.tox.score(Decimal("0"),Decimal("0"))==initial
    for _ in range(20): s.tox.observe_trade(5)
    high=s.tox.score(Decimal("0"),Decimal("0")); s.tox.flow.clear(); s.tox.observe_trade(1); s.tox.observe_trade(-1)
    assert high>Decimal(".4") and s.tox.score(Decimal("0"),Decimal("0"))<high

def test_toxicity_markouts_are_per_lot_and_quotes_widen_then_reduce_size():
    c=Config(); tox=Simulation(c).tox
    neutral=tox.score(Decimal("0"),Decimal("0")); tox.observe_markout(Decimal("-5")); tox.observe_markout(Decimal("5"))
    adverse=tox.score(Decimal("0"),Decimal("0")); low=Strategy(c).quotes(100,Decimal(0),Decimal(0),neutral,Portfolio()); high=Strategy(c).quotes(100,Decimal(0),Decimal(0),adverse,Portfolio())
    assert neutral==0 and adverse>0 and high[0][1]<low[0][1] and high[0][2]<=low[0][2]

def test_sharpe_uses_positive_account_equity_returns():
    sharpe,status,observations,skipped=_sharpe_from_equity([Decimal("100"),Decimal("110"),Decimal("100")])
    assert sharpe.is_finite() and sharpe != 0 and status=="ok" and observations==2 and skipped==0

def test_sharpe_reports_zero_or_negative_equity_without_division():
    for equity in ([Decimal("100"),ZERO],[Decimal("100"),Decimal("-1")]):
        sharpe,status,observations,skipped=_sharpe_from_equity(equity)
        assert sharpe==0 and status=="nonpositive_equity" and observations==0 and skipped==1

def test_sharpe_handles_insufficient_and_zero_variance_returns():
    assert _sharpe_from_equity([Decimal("100")])[1] == "insufficient_positive_equity_returns"
    assert _sharpe_from_equity([Decimal("100"),Decimal("110"),Decimal("121")])[1] == "zero_variance_positive_equity_returns"
