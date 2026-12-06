from decimal import Decimal
from market_maker.core import Config, Order, OrderBook, Portfolio, Side, State, Strategy, Simulation

def test_price_time_matching_partial_fill():
    b=OrderBook(); b.add(Order("b",Side.BUY,101,5)); fills=b.add(Order("a",Side.SELL,100,3))
    assert fills == [("b","a",3,101)]
    assert b.orders["b"].remaining == 2 and b.orders["a"].state == State.FILLED

def test_duplicate_execution_is_idempotent():
    p=Portfolio(); assert p.fill("x",Side.BUY,2,100,2); snapshot=(p.cash,p.inventory,p.fees)
    assert not p.fill("x",Side.BUY,2,100,2) and snapshot==(p.cash,p.inventory,p.fees)

def test_toxicity_withdraws_quotes():
    c=Config(); assert Strategy(c).quotes(100,Decimal(0),Decimal(0),Decimal(".8"),Portfolio()) == []

def test_cancelled_best_is_pruned_and_deeper_order_matches():
    book=OrderBook(); book.add(Order("best",Side.BUY,101,2)); book.add(Order("deep",Side.BUY,100,3))
    assert book.cancel("best") and not book.cancel("best")
    assert book.best(Side.BUY)==100
    assert book.add(Order("sell",Side.SELL,99,2)) == [("deep","sell",2,100)]
    assert book.orders["deep"].remaining==1 and book.best(Side.BUY)==100 and book.valid()

def test_partial_fill_order_and_quantity_rates_are_bounded():
    sim=Simulation(Config()); sim._submit(Side.BUY,100,4); sim._submit(Side.SELL,99,2,"taker")
    result=sim.result("unit")
    assert result["quote_orders_submitted"]==1 and result["quote_orders_filled"]==1
    assert result["quote_quantity_submitted"]==4 and result["quote_quantity_filled"]==2
    assert result["order_fill_rate"]==1 and result["quantity_fill_rate"]==.5
