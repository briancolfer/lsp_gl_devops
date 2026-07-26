import json
from pathlib import Path

import pytest

from lsp_gl.cli import main


def test_cli_help_lists_subcommands(capsys):
    with pytest.raises(SystemExit) as error:
        main(["--help"])

    assert error.value.code == 0
    output = capsys.readouterr().out
    assert "usage:" in output
    assert "cicd" in output
    assert "incident" in output


def test_cicd_cli_prints_decision_json(capsys):
    evaluation = Path(__file__).parents[1] / "examples" / "cicd-evaluation.toml"

    exit_code = main(["cicd", "--evaluation", str(evaluation)])

    assert exit_code == 0
    document = json.loads(capsys.readouterr().out)
    assert document["decision"]["recommendation"] in {"deploy", "review", "hold"}
    assert document["evaluation"]["id"] == "release_readiness"


def test_incident_cli_can_write_output_file(tmp_path):
    evaluation = Path(__file__).parents[1] / "examples" / "incident-evaluation.toml"
    output = tmp_path / "incident-result.json"

    exit_code = main(
        [
            "incident",
            "--evaluation",
            str(evaluation),
            "--output",
            str(output),
        ]
    )

    assert exit_code == 0
    assert output.exists()
    document = json.loads(output.read_text(encoding="utf-8"))
    assert document["decision"]["cause"]["outcome"] in {
        "application",
        "infrastructure",
        "ambiguous",
        "insufficient_evidence",
    }
    assert document["decision"]["recovery"]["outcome"] in {
        "rollback",
        "rollforward",
        "escalate",
    }

