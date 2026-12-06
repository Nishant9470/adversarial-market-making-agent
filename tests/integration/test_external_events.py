import json
from pathlib import Path
import pytest
from market_maker.adapter import EventValidationError, ExecutionUpdate, MarketObservation, OrderIntent
from market_maker.core import Side, Simulation, State

def test_versioned_sample_fixture_runs_end_to_end():
    events=json.loads(Path("data/sample/sample_events.json").read_text())
    result=Simulation().run_events(events)
    assert result["scenario"]=="sample" and result["book_valid"]

@pytest.mark.parametrize("record",[
    {"id":"x","timestamp":0,"kind":"take","payload":[1,0]},
    {"id":"x","timestamp":-1,"kind":"market","payload":[1]},
    {"id":"x","timestamp":0,"kind":"unknown","payload":[]},
    {"id":"x","timestamp":0,"kind":"market","payload":[1],"extra":1},
])
def test_invalid_external_events_are_rejected(record):
    with pytest.raises(EventValidationError): Simulation().run_events([record])

def test_duplicate_event_id_and_adapter_models_are_validated():
    duplicate=[{"id":"x","timestamp":0,"kind":"market","payload":[0]},{"id":"x","timestamp":1,"kind":"quote","payload":[]}]
    with pytest.raises(EventValidationError): Simulation().run_events(duplicate)
    MarketObservation(0,100,0,0,0); OrderIntent("o",Side.BUY,100,1); ExecutionUpdate("o",State.ACK)
    with pytest.raises(EventValidationError): OrderIntent("",Side.BUY,100,1)
