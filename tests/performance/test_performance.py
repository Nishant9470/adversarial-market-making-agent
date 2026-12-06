import time
from market_maker.core import Simulation, Config
def test_high_message_rate_completes_promptly():
    t=time.perf_counter(); Simulation(Config(seed=1)).run("high_rate",1000)
    assert time.perf_counter()-t < 10

def test_ten_x_normal_workload_completes_and_book_is_valid():
    t=time.perf_counter(); result=Simulation(Config(seed=5)).run("normal",3000)
    assert time.perf_counter()-t < 20 and result["book_valid"]
