from market_maker.core import Config, Simulation, Strategy, benchmark

def test_benchmark_uses_same_seed_count_for_all_strategies():
    rows=benchmark([101,103],"normal",80)
    assert [row["samples"] for row in rows] == [2,2,2]
    assert all("median_net_pnl" in row and "mean_adverse_selection_cost" in row and "mean_order_fill_rate" in row and "mean_quantity_fill_rate" in row for row in rows)

def test_benchmark_strategies_receive_identical_generated_event_streams():
    streams=[]
    for toxic,inventory in ((False,False),(False,True),(True,True)):
        cfg=Config(seed=103); sim=Simulation(cfg,Strategy(cfg,toxic,inventory)); sim._scenario("adversarial",80)
        streams.append(sorted(sim.events))
    assert streams[0] == streams[1] == streams[2]
    assert any(event.kind=="take" and len(event.payload)==2 for event in streams[0])
