# Statistische Visualisierungen

Die drei SVG-Grafiken zeigen den veröffentlichten synthetischen Tarif und die abgeschlossene Simulationsstudie zur Altersstruktur. Sie wurden mit Matplotlib erstellt.

## Reproduktion

Vom Repository-Hauptverzeichnis aus (nach Installation von `requirements.txt`):

~~~bash
python docs/figures/visualisierungen.py
~~~

Das Skript schreibt SVGs, PNG-Vorschauen und die verwendeten Zahlen nach `results/visualisierungen/`. Es verwendet die drei Tarif-/Profildateien in `tariff/` und die archivierte Datei [age_study_runs.csv](age_study_runs.csv). Die 250 Zeilen enthalten ausschließlich aggregierte Kennzahlen und Modellspezifikationen von 50 synthetischen Beständen mit jeweils fünf Verfahren, keine individuellen Policen oder Schäden.

- [Schadenhäufigkeit](01_schadenhaeufigkeit.svg) und [Schadenbedarf](02_schadenbedarf.svg): Bonus-Malus 100, Dichte 5.000, ein Versicherungsjahr, Seed 123. Die Modellwahrheit folgt dem bekannten Generator. Ein numerischer Vergleich mit den ursprünglichen Profilen bei Dichte 100 ist im Skript enthalten.
- [Modellkomplexität](03_modellkomplexitaet.svg): Mediane der Parameterzahl und des relativen Prämien-RMSE je Verfahren und Bestandsgröße. Beide Mediane werden separat ermittelt.

Die Kandidatenmenge ist generatorinformiert. Die Grafiken enthalten keine Unsicherheitsintervalle und sind keine externe Validierung. Sie werden bei einem beliebigen neuen Modellfit nicht automatisch ersetzt. Die freigegebenen SVGs konnten in der ursprünglichen Umgebung byteidentisch reproduziert werden; andere Plattformen und Schriftversionen können andere SVG-Bytes erzeugen.
