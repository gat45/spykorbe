"""Only technical markers may leave the serial monitor."""
from monitor import pattern, filtered_event

for msg in ("connect failed status=531", "adv_start rc=7","adv_set_fields rc=4",
            "adv_rsp_set_fields rc=-1","notify rc=12","mtu=256 conn=0",
            "subscribe notify=1","connected conn_handle=0","RX write (24 bytes)",
            "advertising held","delayed disconnect after 300 ms","advertising stopped",
            "disconnect reason=531 mtu=23 notify=0 ram=50000 block=41000"):
    assert pattern.search("I (99) link.ble: "+msg+" private-data")[0]==msg
assert pattern.search("advertising as MuseGadget-ABCDEF")[0]=="advertising as MuseGadget"
assert not pattern.search("passkey 123456")
assert not pattern.search("SDK token: 64 chars")
for tag in ("link.ble","link.ble_central"):
    msg=filtered_event(f"I (99) {tag}: connect failed status=1 private-data")
    assert msg==f"{tag} connect failed status=1"
assert filtered_event("I (99) link.ble: advertising as MuseGadget-ABCDEF")=="link.ble advertising as MuseGadget"
for event in ("orb_ble retry after release", "RX action: get_device_info", "RX action: pairing_encrypted",
              "phone setup: Wi-Fi and account writes open for 10 min",
              "registered; phone setup BLE off at boot", "select Phone setup",
              "TX chunked 584 bytes -> 3 chunks (mtu=256, 250/chunk)"):
    assert filtered_event(event+" private-data")==event
assert filtered_event("RX action: unknown-private-data") is None
print("BLE monitor OK")
