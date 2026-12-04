"""ACE acceptance tests for `014-weather` (`D:/autostack/auto-weather`).

Exercises the real `auto-ui-tool --internal-vm-exec-ace` package lane:
- headless ACE boot (`engine == "package"`, `frames_rendered >= 2`)
- offline deterministic weather load, forecast tab, layout mode, theme, language, and refresh
- persisted `cities.json` / `settings.json` reading, unit/startup mutation, and restart roundtrip
- multi-instance state isolation and negative `AUTO_UI_ENGINE=vm` refusal
"""

from __future__ import annotations

import json
import os
import pathlib
import shutil
import subprocess
import tempfile
import unittest

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
APP_ENTRY = REPO_ROOT / "src" / "front" / "app.at"
DEFAULT_TOOL = pathlib.Path(
    r"D:\autostack\plan-artifacts\plan-064\auto-os\build\debug\auto-ui-tool.exe"
)


def resolve_tool_bin() -> pathlib.Path:
    env_bin = os.environ.get("AUTO_UI_ACE_BIN") or os.environ.get("AUTO_UI_TOOL_BIN")
    if env_bin:
        p = pathlib.Path(env_bin)
        if not p.is_file():
            raise FileNotFoundError(f"AUTO_UI_TOOL_BIN not found: {p}")
        return p
    if DEFAULT_TOOL.is_file():
        return DEFAULT_TOOL
    raise FileNotFoundError(
        f"auto-ui-tool.exe not found at {DEFAULT_TOOL}; set AUTO_UI_TOOL_BIN"
    )


def package_states(ev: dict, instance: int = 0) -> dict:
    sessions = ev.get("sessions") or []
    if not sessions:
        raise AssertionError("evidence missing sessions")
    pkg = sessions[0].get("package_states") or []
    if instance >= len(pkg):
        raise AssertionError(f"missing package_states[{instance}] (len={len(pkg)})")
    return dict(pkg[instance])


def run_ace_weather(
    *,
    script: str = "",
    data_dir: pathlib.Path | None = None,
    offline: bool = True,
    hold_ms: int = 15000,
    min_frames: int = 4,
    tick_ms: int = 50,
    instances: int = 1,
    engine: str = "ace",
    expect_ok: bool = True,
) -> tuple[subprocess.CompletedProcess[str], dict | None]:
    tool = resolve_tool_bin()
    tmp_dir = pathlib.Path(tempfile.mkdtemp(prefix="auto-weather-ace-"))
    ev_path = tmp_dir / "evidence.json"
    own_data = data_dir is None
    if data_dir is None:
        data_dir = tmp_dir / "data"
        data_dir.mkdir(parents=True, exist_ok=True)
    try:
        env = os.environ.copy()
        env["AUTO_UI_ENGINE"] = engine
        env["AUTO_UI_EVIDENCE_PATH"] = str(ev_path)
        env["AUTO_UI_HOLD_MS"] = str(hold_ms)
        env["AUTO_UI_MIN_FRAMES"] = str(min_frames)
        env["AUTO_UI_TICK_INTERVAL_MS"] = str(tick_ms)
        env["AUTO_UI_INSTANCES"] = str(instances)
        env["AUTO_WEATHER_DATA_DIR"] = str(data_dir).replace("\\", "/")
        if offline:
            env["AUTO_WEATHER_OFFLINE"] = "1"
        else:
            env.pop("AUTO_WEATHER_OFFLINE", None)
        if script:
            env["AUTO_UI_SCRIPT"] = script
        else:
            env.pop("AUTO_UI_SCRIPT", None)

        res = subprocess.run(
            [str(tool), "--internal-vm-exec-ace", str(APP_ENTRY)],
            cwd=str(REPO_ROOT),
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=120,
        )
        ev = (
            json.loads(ev_path.read_text(encoding="utf-8"))
            if ev_path.is_file()
            else None
        )
        if expect_ok:
            if res.returncode != 0:
                raise AssertionError(
                    f"auto-ui-tool exited {res.returncode}\nstderr:\n{res.stderr}"
                )
            if ev is None:
                raise AssertionError(f"evidence file missing\nstderr:\n{res.stderr}")
            if ev.get("engine") != "package":
                raise AssertionError(
                    f"expected engine=='package', got {ev.get('engine')!r}"
                )
            if ev.get("errors"):
                raise AssertionError(f"unexpected ACE errors: {ev['errors']!r}")
        return res, ev
    finally:
        if own_data:
            shutil.rmtree(tmp_dir, ignore_errors=True)
        else:
            ev_path.unlink(missing_ok=True)
            shutil.rmtree(tmp_dir, ignore_errors=True)


class WeatherAceAcceptanceTests(unittest.TestCase):
    def test_01_boot_offline_and_ui_controls(self) -> None:
        """Boot cleanly in offline mode and exercise forecast, layout, theme, lang, refresh."""
        _, ev = run_ace_weather(
            script=(
                "6:send:0:SetForecastTab:daily,"
                "10:send:0:SetLayout:portrait,"
                "14:send:0:ToggleTheme,"
                "18:send:0:SetLang:en,"
                "26:send:0:Refresh"
            ),
            min_frames=36,
        )
        assert ev is not None
        self.assertGreaterEqual(int(ev.get("frames_rendered") or 0), 2)
        st = package_states(ev, 0)
        self.assertEqual(st.get("live"), True)
        self.assertEqual(st.get("forecast_tab"), "daily")
        self.assertEqual(st.get("layout_mode"), "portrait")
        self.assertEqual(st.get("dark_mode"), False)
        self.assertEqual(st.get("lang"), "en")
        self.assertIn("local-offline", str(st.get("source_label") or ""))

    def test_02_persisted_cities_settings_and_restart_roundtrip(self) -> None:
        """Read pre-existing cities/settings, mutate units/startup, and verify across restart."""
        data_dir = pathlib.Path(tempfile.mkdtemp(prefix="auto-weather-persist-"))
        try:
            (data_dir / "cities.json").write_text(
                json.dumps(
                    {
                        "cities": [
                            {"id": "31.23_121.47", "name": "上海", "lat": "31.23", "lon": "121.47"},
                            {"id": "39.90_116.40", "name": "北京", "lat": "39.90", "lon": "116.40"},
                        ]
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            (data_dir / "settings.json").write_text(
                json.dumps(
                    {
                        "temp_unit": "c",
                        "wind_unit": "kmh",
                        "lang": "zh",
                        "startup": "last",
                        "last_id": "39.90_116.40",
                    }
                ),
                encoding="utf-8",
            )

            _, ev1 = run_ace_weather(
                data_dir=data_dir,
                script=(
                    "12:send:0:SetTempUnit:f,"
                    "24:send:0:SetWindUnit:ms,"
                    "36:send:0:CycleStartup"
                ),
                min_frames=50,
            )
            assert ev1 is not None
            st1 = package_states(ev1, 0)
            self.assertEqual(st1.get("cur_id"), "39.90_116.40")
            self.assertEqual(st1.get("cur_name"), "北京")
            self.assertEqual(st1.get("s_temp_unit"), "f")
            self.assertEqual(st1.get("s_wind_unit"), "ms")
            self.assertEqual(st1.get("s_startup"), "main")
            persisted = json.loads((data_dir / "settings.json").read_text(encoding="utf-8"))
            self.assertEqual(persisted.get("temp_unit"), "f")
            self.assertEqual(persisted.get("wind_unit"), "ms")
            self.assertEqual(persisted.get("startup"), "main")

            _, ev2 = run_ace_weather(data_dir=data_dir, min_frames=16)
            assert ev2 is not None
            st2 = package_states(ev2, 0)
            self.assertEqual(st2.get("s_temp_unit"), "f")
            self.assertEqual(st2.get("s_wind_unit"), "ms")
            self.assertEqual(st2.get("s_startup"), "main")
            self.assertEqual(st2.get("cur_id"), "31.23_121.47")
        finally:
            shutil.rmtree(data_dir, ignore_errors=True)

    def test_03_multi_instance_isolation(self) -> None:
        """Two concurrent widget instances keep isolated layout and theme states."""
        _, ev = run_ace_weather(
            instances=2,
            script=(
                "6:send:0:SetLayout:portrait,"
                "10:send:0:SetForecastTab:daily,"
                "14:send:1:ToggleTheme"
            ),
            min_frames=20,
        )
        assert ev is not None
        st0 = package_states(ev, 0)
        st1 = package_states(ev, 1)
        self.assertEqual(st0.get("layout_mode"), "portrait")
        self.assertEqual(st0.get("forecast_tab"), "daily")
        self.assertEqual(st0.get("dark_mode"), True)
        self.assertEqual(st1.get("layout_mode"), "landscape")
        self.assertEqual(st1.get("dark_mode"), False)

    def test_04_negative_vm_engine_refused(self) -> None:
        """Explicitly refuse AUTO_UI_ENGINE=vm on the ACE entry."""
        res, _ = run_ace_weather(engine="vm", hold_ms=1000, min_frames=1, expect_ok=False)
        self.assertNotEqual(res.returncode, 0)


if __name__ == "__main__":
    unittest.main()
