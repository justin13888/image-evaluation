from bench_lib.execution import system_info


def _cpus(root, speeds):
    for cpu, khz in speeds.items():
        directory = root / f"cpu{cpu}" / "cpufreq"
        directory.mkdir(parents=True)
        (directory / "cpuinfo_max_freq").write_text(f"{khz}\n")


def test_efficiency_cores_are_never_the_timing_core(tmp_path, monkeypatch):
    monkeypatch.setattr(system_info, "CPU_SYSFS", str(tmp_path))
    fast = {2: 5_800_000, 4: 6_000_000, 6: 5_800_000}
    _cpus(tmp_path, fast | {8: 4_400_000, 9: 4_400_000})
    assert system_info.fastest_core([2, 4, 6, 8, 9]) == 6


def test_unknown_clocks_fall_back_to_the_last_core(tmp_path, monkeypatch):
    monkeypatch.setattr(system_info, "CPU_SYSFS", str(tmp_path))
    assert system_info.fastest_core([1, 2, 3]) == 3


def test_conditions_are_reported_on_this_machine():
    conditions = system_info.get_timing_conditions()
    assert conditions["virtual_machine"] in (True, False, None)
    assert conditions["load_average_1m"] >= 0
