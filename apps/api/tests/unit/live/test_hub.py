"""Who the hub passes signals to."""

import uuid

from spendnice.modules.live import LiveHub

ANANYA, ROHAN = uuid.uuid4(), uuid.uuid4()


async def test_signals_all_of_a_users_sockets_and_nobody_elses() -> None:
    hub = LiveHub()
    with hub.join(ANANYA) as phone, hub.join(ANANYA) as laptop, hub.join(ROHAN) as his:
        hub.signal(ANANYA)
        hub.signal(ANANYA)
        assert await phone.wait(seconds=5)
        assert await laptop.wait(seconds=5)
        # Two signals in a row need only one refresh.
        assert not await phone.wait(seconds=0)
        assert not await his.wait(seconds=0)
    hub.signal(ANANYA)  # nobody left to hear it


async def test_a_lost_listener_drops_everyone() -> None:
    hub = LiveHub()
    hub.listening()
    with hub.join(ANANYA) as hers, hub.join(ROHAN) as his:
        hub.stopped_listening()
        assert await hers.wait(seconds=5)
        assert hers.is_dropped
        assert his.is_dropped
    assert not hub.is_listening
