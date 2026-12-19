"""Filter telemetry. Optional --mp3 or --loopback runs a local audio test."""
import re
import sys
import time

pattern = re.compile(
    r"local audio disabled: no PDM, buzzer low|headset call start"
    r"|orb_audio (?:mute=\d mirror=\d quiet=\d|peak=\d+ out=\d+ frames=\d+|write_failed=1)"
    r"|recorded [0-9.]+s(?: \(max\))?: rms -?[0-9.]+ dBFS, peak -?[0-9.]+ dBFS|muse reply: [0-9.]+s of audio"
    r"|mp3 selftest: \d+ bytes, \d+ frames at \d+ Hz -> \d+ samples \([0-9.]+ s\) in \d+ ms"
    r"|mp3 selftest: (?:allocation|task) failed|speaker speech chain (?:on|off)|no memory to keep a note"
    r"|loopback: speaker vol \d+|loopback test skipped|no speaker for loopback test"
    r"|gain +\d+: floor -?\d+/-?\d+ \|(?: \d+:-?\d+/-?\d+){8} \| peak -?[0-9.]+ dBFS"
    r"|@spk.dsp (?:on|off)[ 0-9.,:/\-]*|cmd test\.loopback= -> ok"
    r"|spykorbe: (?:memory (?:restored n=\d+|commit=\w+|skipped|unreadable)|ram=\d+ min=\d+ block=\d+ psram=\d+ stack=\d+|n=\d+ peak_us=\d+ pulse=\d+)"
    r"|next_us=\d+ next_ram=\d+ next_psram=\d+|channel=\d+ mse_e12=\d+ hold_e12=\d+"
    r"|RX action: (?:get_device_info|pairing_client_hello|pairing_encrypted|provision_v2)\b"
    r"|TX chunked \d+ bytes -> \d+ chunks \(mtu=\d+, \d+/chunk\)"
    r"|phone setup: Wi-Fi and account writes open for 10 min"
    r"|registered; phone setup BLE off at boot|setup complete; turning phone setup BLE off"
    r"|select Phone setup\b|error: locked: use Phone setup or reset pairing"
    r"|advertising as MuseGadget(?=-)|advertising (?:held|paused|stopped|again)"
    r"|adv_(?:start|set_fields|rsp_set_fields) rc=-?\d+|notify rc=-?\d+"
    r"|connect failed status=-?\d+|delayed disconnect after \d+ ms"
    r"|disconnect reason=\d+(?: mtu=\d+ notify=\d+ ram=\d+ block=\d+)?"
    r"|orb_ble retry after release"
    r"|orb_ble ms=\d+ interval=\d+ updates=\d+ mtu_event=\d+ sub_ever=\d+ cccd=\d+ restored=\d+ reads=\d+ writes=\d+ err=\d+"
    r"|orb_call ready=1 psram=\d+ largest=\d+|no memory for calls|live after \d+ ms"
    r"|realtime: HTTP \d+ after \d+ ms|realtime stream (?:ended|failed) \(HTTP \d+\)"
    r"|\d+ audio frames played, \d+ dropped, \d+ bad audio|backend_unavailable|call unavailable"
    r"|world phase=\d+ next=\d+ evidence=\d+ used=\d+ ram=\d+ dma=\d+ ext=\d+ block=\d+ cost=\d+"
    r"|world scored=\d+ hits=\d+ hold=\d+ gaps=\d+ deferred=\d+|world metric=\d+ mae=\d+ hold=\d+"
    r"|world (?:save=\w+|restored|read-only)"
    r"|orb_call rx_peak=\d+ chunks=\d+|@call.last reply audio: \d+ underruns, \d+ ms silence"
    r"|orb_wifi ms=\d+ min=\d+ max=\d+ aps=\d+|orb_wifi nap_deferred=1"
    r"|orb_dma start=\d+ block_start=\d+ end=\d+ block_end=\d+"
    r"|[Oo]ut of memory|no memory|connect failed|turn failed|turn done|voice note: [0-9.]+s"
    r"|sent [0-9.]+s of speech|chat/stream ack|mic backlog full|turn cancelled|reply audio: [0-9]+ Hz|reply audio after [0-9.]+s|showing message(?= )"
    r"|vol \d+(?: \(speaker off\))?, mic \d+ dB|playback timing: longest_write_gap_ms=\d+ empty_in_tail=\d+ write_errors=\d+"
    r"|self-test @ \d+ dB: mic L -?[0-9.]+ dBFS \(peak \d+, dc -?\d+\), R -?[0-9.]+ dBFS"
    r"|mtu=\d+ conn=\d+|subscribe notify=\d+|RX write \(\d+ bytes\)|connected conn_handle=\d+"
    r"|scan complete, \d+ APs found|free heap \d+ internal, \d+ psram"
    r"|self-test: capture \d+ Hz, playback \d+ Hz|Guru Meditation|assert failed|abort\(\)"
    r"|BLE setup task allocation failed|SDK token:\s+(?:set|missing|present|configured|none|stored|not set)\b"
    r"|pairing_client_hello|pairing_confirmed|error_pairing_unavailable|invalid stored SDK token")

def filtered_event(line):
    match=pattern.search(line)
    if not match:
        return None
    # Never echo the rest of the log line, even on a failed connection.
    source=re.search(r"\b(link\.ble(?:_central)?):\s*$",line[:match.start()])
    return (source[1]+" " if source else "") + match[0]


if __name__=="__main__":
    from connecter_muse import open_stick, read_status, describe
    with open_stick() as port:
        if "--mp3" in sys.argv or "--loopback" in sys.argv:
            if "--restart" in sys.argv or ("--mp3" in sys.argv and "--loopback" in sys.argv):
                raise SystemExit("Run one audio test at a time on an already booted Plus2")
            print(describe(read_status(port)), flush=True)
            port.write(b">spk.dsp?\n")
            # The built-in tone sweep temporarily varies the gain, then restores it.
            port.write(b"m" if "--mp3" in sys.argv else b">test.loopback\n")
        if "--restart" in sys.argv:
            port.rts=True
            time.sleep(.15)
            port.rts=False
        start=time.monotonic()
        while time.monotonic()-start<float(sys.argv[1]):
            line=port.readline(1600).decode(errors="ignore")
            if re.search(r"SDK token:\s+\d+ chars",line):
                print("SDK token present",flush=True)
            event=filtered_event(line)
            if event:
                print(round(time.monotonic()-start,1),event,flush=True)
        print(describe(read_status(port)))
