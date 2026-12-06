from market_maker.core import Config, Simulation
def test_adversarial_sequence_does_not_corrupt_accounting():
    s=Simulation(Config(seed=19)); result=s.run("adversarial",200)
    gross,_,net=s.portfolio.mark(s.mid)
    assert result["book_valid"] and str(net)==result["net_pnl"] and len(s.portfolio.applied)==s.fills
