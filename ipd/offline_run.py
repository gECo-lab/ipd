"""Executa a simulação IPD fora do notebook, usando o EcoSimpy 0.0.4.

O EcoSimpy é usado como biblioteca (pip install EcoSimpy), sem o antigo
kernel/ecosimp.py. Os arquivos lidos são:

    config.json                 caminhos da aplicação (app, models, scenarios,
                                runs, results, analisys)
    models/<model_file>         definição do modelo (padrão: model.json)
    scenarios/<scenarios_file>  definição dos cenários (padrão: scenarios.json)

Os resultados são gravados pelos observadores em
runs/<simulação>_<observador>_<data-hora>.parquet.

Exemplos:
    python offline_run.py
    python offline_run.py -m model_zero_det_C2.json -s zero_det_scn_C2.json
    python offline_run.py -m model_AKB.json -s scn_AKB.json --seed 42 --keep-runs
"""

import argparse
import json
import os
import random
import sys
from pathlib import Path

import numpy as np
from EcoSimpy import make_config_json

APP_DIR = Path(__file__).resolve().parent

# Permite importar ipd_simulation, agents e spaces da aplicação
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

from ipd_simulation import IPDSimulation  # noqa: E402


def parse_args():
    parser = argparse.ArgumentParser(description="Executa a simulação IPD (EcoSimpy 0.0.4).")
    parser.add_argument("-c", "--config", default=str(APP_DIR / "config.json"),
                        help="arquivo de configuração de caminhos (padrão: config.json da aplicação)")
    parser.add_argument("-m", "--model", default="model.json",
                        help="arquivo do modelo, dentro de paths.models (padrão: model.json)")
    parser.add_argument("-s", "--scenarios", default="scenarios.json",
                        help="arquivo de cenários, dentro de paths.scenarios (padrão: scenarios.json)")
    parser.add_argument("--seed", type=int, default=None,
                        help="semente para resultados reproduzíveis (padrão: aleatória)")
    parser.add_argument("--keep-runs", action="store_true",
                        help="não apaga os arquivos .parquet/.csv existentes em paths.runs")
    return parser.parse_args()


def load_config(config_path):
    """Lê o config.json; se o padrão não existir, gera-o com make_config_json."""
    if not config_path.exists():
        if config_path == APP_DIR / "config.json":
            print(f"{config_path} não encontrado: gerando com make_config_json.")
            make_config_json(str(APP_DIR))
        else:
            sys.exit(f"Arquivo de configuração não encontrado: {config_path}")

    with open(config_path, encoding="utf-8") as f:
        paths = json.load(f)["paths"]

    required = ("app", "models", "scenarios", "runs")
    missing = [k for k in required if k not in paths]
    if missing:
        sys.exit(f"{config_path}: faltam as chaves {missing} em 'paths'.")

    if Path(paths["app"]).resolve() != APP_DIR:
        print(f"Aviso: paths.app ({paths['app']}) difere do diretório deste script ({APP_DIR}).\n"
              f"       Os módulos agents/ e spaces/ serão importados de paths.app.")
    return paths


def main():
    args = parse_args()
    config_path = Path(args.config).resolve()
    paths = load_config(config_path)

    model_path = Path(paths["models"]) / args.model
    scenarios_path = Path(paths["scenarios"]) / args.scenarios
    for p in (model_path, scenarios_path):
        if not p.exists():
            sys.exit(f"Arquivo não encontrado: {p}")

    runs_dir = Path(paths["runs"])
    runs_dir.mkdir(parents=True, exist_ok=True)
    if "results" in paths:
        Path(paths["results"]).mkdir(parents=True, exist_ok=True)

    # Semente: o EcoSimpy usa Simulation.random; as estratégias e as
    # variáveis estocásticas (var_dist) usam random e np.random globais.
    if args.seed is not None:
        random.seed(args.seed)
        np.random.seed(args.seed)

    print(f"Configuração: {config_path}")
    print(f"Modelo:       {model_path}")
    print(f"Cenários:     {scenarios_path}")
    print(f"Resultados:   {runs_dir}")

    # O Simulation lê o config como app_dir + "/" + config_file; passar o
    # diretório do config permite usar um config fora da aplicação.
    sim = IPDSimulation(
        str(config_path.parent),
        config_path.name,
        args.model,
        args.scenarios,
        clean_run=not args.keep_runs,
        seed=args.seed,
    )
    sim.execute_simulation()

    outputs = sorted(runs_dir.glob("*.parquet"))
    print(f"\nSimulação concluída: {len(outputs)} arquivo(s) parquet em {runs_dir}")
    for f in outputs:
        print(f"  {f.name}")


if __name__ == "__main__":
    os.chdir(APP_DIR)
    main()
