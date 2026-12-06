from market_maker.core import Config, Simulation, Side

def test_hard_inventory_limit_never_exceeded():
    sim=Simulation(Config(seed=8,max_inventory=3,max_order_qty=3,max_notional=1000)); sim.run("one_sided",150)
    assert abs(sim.portfolio.inventory)<=3
def test_cancelled_order_cannot_fill():
    sim=Simulation(); sim._submit(Side.BUY,100,1); oid=next(iter(sim.orders)); assert sim.book.cancel(oid)
    assert sim.book.add(sim.orders[oid]) == [] and sim.orders[oid].state.name == "CANCELLED"
def test_tick_prices_and_non_crossed_book():
    sim=Simulation(); sim.run("adversarial",100)
    assert all(o.price % sim.cfg.tick == 0 for o in sim.orders.values()) and sim.book.valid()

def test_stale_data_and_kill_switch_reject_new_mm_orders():
    sim=Simulation(Config(stale_after=1)); sim.now=10; sim.last_market_timestamp=0; sim._submit(Side.BUY,100,1)
    assert next(iter(sim.orders.values())).state.name == "REJECTED"

def test_max_order_quantity_and_notional_rejections_never_reach_book():
    sim=Simulation(Config(max_order_qty=2)); sim._submit(Side.BUY,100,3)
    assert next(iter(sim.orders.values())).state.name == "REJECTED" and not sim.book.orders
    sim=Simulation(Config(max_notional=100,max_inventory=10)); sim._submit(Side.BUY,101,1)
    assert next(iter(sim.orders.values())).state.name == "REJECTED" and not sim.book.orders
    sim=Simulation(); sim.risk.kill=True; sim._submit(Side.BUY,100,1)
    assert next(iter(sim.orders.values())).state.name == "REJECTED"
