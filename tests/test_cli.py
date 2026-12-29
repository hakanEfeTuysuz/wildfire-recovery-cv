from types import SimpleNamespace

import pandas as pd
import pytest

from wildfire import cli


@pytest.fixture
def fake_env(tmp_path, monkeypatch):
    """Gerçek outputs/ klasörüne ve alt süreçlere dokunmadan cli'yi çalıştırır."""
    called = []
    fail_on = set()

    def fake_event_paths(event, create=False):
        tables = tmp_path / "tables"
        logs = tmp_path / "logs"
        if create:
            tables.mkdir(parents=True, exist_ok=True)
            logs.mkdir(parents=True, exist_ok=True)
        return SimpleNamespace(tables_dir=tables, logs_dir=logs)

    def fake_run_step(name, script, event_name, logs_dir):
        called.append(name)
        code = 1 if name in fail_on else 0
        return code, 1.0, 0.5, 128.0

    monkeypatch.setattr(cli, "event_paths", fake_event_paths)
    monkeypatch.setattr(cli, "run_step", fake_run_step)
    return SimpleNamespace(
        called=called,
        fail_on=fail_on,
        perf_csv=tmp_path / "tables" / "performance.csv",
    )


def test_parser_extras_ve_bilinmeyen_adim():
    args = cli.build_parser().parse_args(
        ["marmaris", "--extras", "--skip", "het_unburned"]
    )
    assert args.event == "marmaris"
    assert args.extras is True
    assert args.skip == ["het_unburned"]

    # benchmark_dense_date CLI dışında bırakıldığı için reddedilmeli
    with pytest.raises(SystemExit):
        cli.build_parser().parse_args(["marmaris", "--only", "benchmark_dense_date"])


def test_varsayilan_ve_extras_ayrimi_ve_csv_sirasi(fake_env):
    assert cli.run_pipeline("marmaris") == 0
    assert fake_env.called == [s[0] for s in cli.STEPS]

    fake_env.called.clear()
    assert cli.run_pipeline("marmaris", extras=True) == 0
    assert fake_env.called == [s[0] for s in cli.EXTRA_STEPS]

    # Ana adımlar silinmemeli ve performance.csv sırası ALL_STEPS ile aynı olmalı
    perf = pd.read_csv(fake_env.perf_csv)
    assert list(perf["adim"]) == [s[0] for s in cli.ALL_STEPS]
    by_step = perf.set_index("adim")["ag_erisimi"]
    assert by_step["het_unburned"] == "evet"
    assert by_step["compare_curves"] == "hayır"


def test_only_ve_skip_davranisi(fake_env):
    # --extras yazmadan da --only ek adımı çalıştırabilmeli
    assert cli.run_pipeline("marmaris", only=("het_unburned",)) == 0
    assert fake_env.called == ["het_unburned"]

    fake_env.called.clear()
    assert cli.run_pipeline("marmaris", extras=True, skip=("het_unburned",)) == 0
    assert fake_env.called == ["compare_curves", "het_h1_test", "het_model_year"]


def test_from_grup_kontrolu(fake_env):
    assert cli.run_pipeline("marmaris", start="het_model_year", extras=True) == 0
    assert fake_env.called == ["het_model_year", "het_unburned"]

    fake_env.called.clear()
    # Yanlış gruptaki adımla --from hata dönmeli, adım çalıştırmamalı
    assert cli.run_pipeline("marmaris", start="compare_curves", extras=False) == 1
    assert cli.run_pipeline("marmaris", start="compute_dnbr", extras=True) == 1
    assert fake_env.called == []


def test_hata_zinciri_durdurur(fake_env):
    fake_env.fail_on.add("het_h1_test")
    assert cli.run_pipeline("marmaris", extras=True) == 1
    assert fake_env.called == ["compare_curves", "het_h1_test"]

    perf = pd.read_csv(fake_env.perf_csv).set_index("adim")
    assert perf.loc["compare_curves", "cikis_kodu"] == 0
    assert perf.loc["het_h1_test", "cikis_kodu"] == 1


def test_bos_adim_listesi_csv_olusturmaz(fake_env):
    assert cli.run_pipeline("marmaris", only=("compare_curves",), skip=("compare_curves",)) == 0
    assert fake_env.called == []
    assert not fake_env.perf_csv.exists()