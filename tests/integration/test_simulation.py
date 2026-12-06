from market_maker.core import Config, Simulation
def test_same_seed_replays_identically():
    first,second=Simulation(Config(seed=13)).run("normal",80),Simulation(Config(seed=13)).run("normal",80)
    for key in ("runtime_seconds","events_per_second"): first.pop(key); second.pop(key)
    assert first == second
def test_all_scenarios_complete_with_valid_book():
    for s in ["normal","high_volatility","low_liquidity","jump","informed","one_sided","adversarial","delayed","high_rate"]:
        assert Simulation(Config(seed=3)).run(s,60)["book_valid"]
