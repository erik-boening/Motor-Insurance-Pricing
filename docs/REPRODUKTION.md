# Reproduktion und technische Nachweise

Die fachlichen Herleitungen und aktuellen Ergebnisse stehen in der [Methodik](METHODIK.md). Die früheren Studien sind im [Studienarchiv](STUDIENARCHIV.md) beschrieben; Prüfsummen, historische Prüfungen und Herkunftsnachweise im [technischen Anhang](TECHNISCHER_ANHANG.md). Hier stehen die Ausführungsbefehle und die Übersicht über den Modellcode.

## Schnellstart

Python 3.13, vom Repository-Hauptverzeichnis aus:

~~~bash
python -m pip install -r requirements.txt
python -m pytest -q
python -m src.demo --output results/selected
python docs/figures/visualisierungen.py
~~~

Die Grafikdateien basieren auf dem veröffentlichten Beispielbestand und der archivierten Altersstudie. Das Skript berechnet daraus lediglich die Darstellung, keine neuen Fits. Die [Grafikdokumentation](figures/README.md) nennt Eingaben und Grenzen.

## Modellcode im Überblick

Der Einstiegspunkt `python -m src.demo` führt standardmäßig `src.selected_tariff.run` aus. Die folgenden Module bilden den Rechenweg des aktuellen Tarifs ab:

| Modul | Aufgabe |
|---|---|
| `src/synthetic.py` | Simulation der Policen und Einzelschäden; analytische Modellwahrheit |
| `src/load.py` | Zusammenführen von Policen und Schäden, Konsistenzprüfung |
| `src/prepare.py` | TRAIN/TEST-Trennung, Merkmalskodierung und Schadenkappung |
| `src/models.py` | GLM-Schätzung, Prüfung der Identifizierbarkeit, Schadenbedarfskomponenten |
| `src/age_selection.py` | Kreuzvalidierung und Auswahl der Frequenz- und Schadenhöhenmodelle |
| `src/selected_tariff.py` | Schätzung des ausgewählten Tarifs, Faktoren, Prognosen und Export |
| `src/evaluation.py` | Kennzahlen und Testbestandsauswertung |
| `src/tariff_workbook.py` | Aktualisierung der Excel-Vorlage |

Die Vergleichsverfahren und Simulationsstudien nutzen dieselben Modell- und Aufbereitungsfunktionen. Die Module `src/selection.py`, `src/current_tariff.py`, `src/nested_validation.py`, `src/tail_study.py`, `src/confirmation.py` und `src/study_summary.py` sind für die früheren Spezifikationen und die Studien relevant. `src/portfolio_snapshot.py`, `src/release_check.py`, `tests/` und `.github/` dienen der technischen Reproduktion und Qualitätssicherung.

## Reproduktion der Altersstudie

Reproduktion: `python -m src.age_selection --n 6500 --repetitions 30 --output age6500.csv` und entsprechend `--n 25000 --repetitions 20`. Die separat archivierte, nach n/seed/method sortierte kombinierte Datei age_study_runs.csv hat 250 Zeilen und SHA-256 a792b93adcacac78ddd839fa6f4f1ce7d6b7d658d155c9e3684f0399ad18ee62. Die ursprüngliche Durchführung ist im [technischen Anhang](TECHNISCHER_ANHANG.md#ursprüngliche-durchführung-der-altersstudie) dokumentiert. Eine ergänzende Auswertung vom 02.12.2026 berichtet für den veröffentlichten Repository-Code unter Python 3.13.18 mit den festgelegten Paketversionen die Reproduktion aller 250 Studienzeilen: identische Modellwahl und Parameterzahlen, maximale absolute RMSE-Abweichung von 3 · 10⁻¹⁵. Eine neue externe Validierung liegt damit nicht vor.

## Weitere Modellläufe

Weitere Reproduktionsbefehle (historische Tarifstände und Studien):

~~~bash
python -m src.demo --output results/fixed --fixed
python -m src.demo --output results/legacy --legacy --cv
python -m src.selection --output results/selection
python -m src.tail_study --output results/tail
python -m src.confirmation --output results/confirmation
python -m src.study_summary results/confirmation/runs.csv --output results/rmse_summary
python -m src.age_selection --n 6500 --repetitions 30 --output age6500.csv
python -m src.age_selection --n 25000 --repetitions 20 --output age25000.csv
~~~

## Prüfung des aktuellen Excel-Layouts

Die Arbeitsmappe in `tariff/` dient als Vorlage und enthält die Excel-Formeln sowie den vollständigen Rechenweg. Der Export aktualisiert Modellwerte und  Erläuterungen, nicht das Layout. Bei anderer Merkmalsstruktur oder anderen Altersgrenzen verwendet der Export den Rechner.

Der Vorlagenexport wurde lokal mit den vorhandenen Referenzergebnissen geprüft. Alle 2.450 Formeln und beide Diagramme blieben erhalten. Ein Test mit veränderter Basisfrequenz hat die Parameter und das erläuterte Referenzprofil aktualisiert. Die erzeugte Arbeitsmappe besitzt keine vorausberechneten Formelwerte; die Excel-Datei berechnet sie beim Öffnen neu. Der vollständige Regressionstest und die Freigabeprüfung erfolgen in der Repository-CI. Die statische Vorschaugrafik zeigt den veröffentlichten Beispielbestand, nicht das Ergebnis jedes beliebigen neuen Modelllaufs.
