import argparse, json
from pathlib import Path
from market_maker.core import Config, Simulation, benchmark
def main():
    p=argparse.ArgumentParser(description="Deterministic adversarial market-making simulator")
    sub=p.add_subparsers(dest="cmd",required=True); r=sub.add_parser("run"); b=sub.add_parser("benchmark")
    for x in (r,b): x.add_argument("--output",required=True)
    r.add_argument("--scenario",default="normal",choices=["normal","high_volatility","low_liquidity","jump","informed","one_sided","adversarial","delayed","high_rate"]); r.add_argument("--seed",type=int,default=7); r.add_argument("--events",type=int,default=300); r.add_argument("--max-inventory",type=int,default=30); r.add_argument("--input",help="normalized JSON event fixture")
    b.add_argument("--seeds",default="7,11,19"); b.add_argument("--scenario",default="adversarial"); b.add_argument("--events",type=int,default=500)
    a=p.parse_args()
    if a.cmd=="run":
        sim=Simulation(Config(seed=a.seed,max_inventory=a.max_inventory)); result=sim.run_events(json.loads(Path(a.input).read_text()),"sample") if a.input else sim.run(a.scenario,a.events)
    else: result={"scenario":a.scenario,"results":benchmark([int(x) for x in a.seeds.split(",")],a.scenario,a.events)}
    Path(a.output).write_text(json.dumps(result,indent=2)+"\n"); print(json.dumps(result,indent=2))
if __name__ == "__main__": main()
