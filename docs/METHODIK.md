# Methodik

Diese Seite beschreibt den auf Trainingsdaten ausgewählten Tarif in `tariff/`, seine mathematische Grundlage, die Altersstudie und die Grenzen des Beispielbestands. Frühere Spezifikationen und die zugehörigen Studien stehen im [Studienarchiv](STUDIENARCHIV.md); technische Nachweise im [technischen Anhang](TECHNISCHER_ANHANG.md).

Der **Kalibrierungsfaktor** $`c`$ gleicht den geschätzten gekappten Schadenaufwand an die Summe der auf die Kappungsgrenze begrenzten Einzelschäden im Trainingsbestand an. Er ist der Quotient aus beobachtetem und vor der Kalibrierung geschätztem gekapptem Schadenaufwand. Bei $`c=1`$ stimmen diese Summen bereits überein; eine Niveauanpassung ist nicht erforderlich. Bei $`c>1`$ wird der geschätzte gekappte Schadenbedarf erhöht, bei $`c<1`$ gesenkt. Der separate Großschadenexzess bleibt davon unberührt.

Für die [frühere feste Spezifikation](STUDIENARCHIV.md#warum-der-kalibrierungsfaktor-bei-der-festen-spezifikation-gleich-1-ist) folgt $`c=1`$ aus den Schätzgleichungen. Bei der aktuellen, getrennten Auswahl der Altersstrukturen für Frequenz und Schadenhöhe gilt diese Identität nicht allgemein. Für den Beispielbestand ergibt sich $`c\approx1{,}000547`$. Die Kalibrierung auf Trainingsdaten ist kein Nachweis der Prognosegüte auf neuen Daten. Die mathematische Herleitung folgt im nächsten Abschnitt.

## Aktuelles Modell: mathematische Herleitung

Für Police $`i`$ seien $`e_i>0`$ die Exposure, $`N_i`$ die Schadenanzahl und $`Y_{ij}>0`$ die Einzelschäden. $`x_i,z_i`$ enthalten jeweils einen Intercept und die verwendeten Risikomerkmale.

**Frequenz.** Es gilt $`N_i\mid x_i,e_i\sim\mathrm{Poisson}(e_i\lambda_i)`$ mit $`\lambda_i=\exp(x_i^\top\beta)`$. Die Log-Likelihood lautet

$$
\ell(\beta)=\sum_i[N_i(\log e_i+x_i^\top\beta)-e_i\exp(x_i^\top\beta)-\log(N_i!)].
$$

Der Offset $`\log e_i`$ hat Koeffizient 1. Ableitung nach dem Intercept liefert bei endlichem konvergiertem Maximum $`\sum_i(N_i-e_i\widehat\lambda_i)=0`$. Die Frequenzbalance auf TRAIN folgt also aus der Score-Gleichung.

**Schadenhöhe.** Für eine aus TRAIN-Einzelschäden bestimmte Kappungsgrenze $`u`$ sei $`B_{ij}=\min(Y_{ij},u)`$, $`E_{ij}=(Y_{ij}-u)_+`$. Dann ist $`Y_{ij}=B_{ij}+E_{ij}`$. Für $`N_i>0`$ modellieren wir $`\bar B_i=N_i^{-1}\sum_jB_{ij}`$ mit $`\mu_i=\exp(z_i^\top\gamma)`$. Unter bedingt unabhängigen, gleich verteilten Einzelschäden mit Varianz $`\phi\mu_i^2`$ ergibt sich $`\mathrm{Var}(\bar B_i\mid N_i,z_i)=\phi\mu_i^2/N_i`$. Daher analytische Gewichte $`N_i`$ (var_weights), nicht $`N_i`$ Wiederholungen derselben Policenmittel-Beobachtung. Die gewichtete Gamma-Deviance ist

$$
D_\Gamma=2\sum_{i:N_i>0}N_i\left[\frac{\bar B_i}{\mu_i}-1-\log\left(\frac{\bar B_i}{\mu_i}\right)\right].
$$

Der gekappte Schadenanteil entspricht der in der versicherungsmathematischen Literatur verwendeten begrenzten Schadenzufallsvariable (*limited loss variable*). Für eine nichtnegative Schadenhöhe $`Y`$ und eine feste Kappungsgrenze $`u>0`$ ist ihr Erwartungswert (*limited expected value*, LEV)

$$
\mathbb E[\min(Y,u)]=\int_0^u [1-F_Y(y)]\,\mathrm dy.
$$

Der Großschadenexzess $`(Y-u)_+`$ erfasst nur den über die Grenze hinausgehenden Betrag. Auch Schäden oberhalb der Grenze tragen daher mit dem Betrag $`u`$ zum gekappten Schadenanteil bei. Es handelt sich nicht um eine Zerlegung in zwei bedingte Schadenhöhenverteilungen. Weiterführende Literatur zur begrenzten Schadenzufallsvariable: Klugman, Panjer und Willmot (2019), siehe Literaturhinweise am Ende.

Die Gamma-Varianzfunktion ist eine Arbeitsannahme: Kappung erzeugt eine Punktmasse bei $`u`$; die Schadenmischung ist nicht exakt Gamma. Insbesondere sind nominale Wald-Intervalle keine vollständigen Unsicherheitsintervalle.

**Prämie.** Bei bedingt gleicher mittlerer Einzelschadenhöhe unabhängig von der Anzahl ist der erwartete aggregierte Schaden gleich $`e_i\lambda_i\,\mathbb E[Y\mid x_i]`$. Der Tarif approximiert den gekappten Schadenanteil mit dem Gamma-GLM und den Exzess pro Schaden mit einem gemeinsamen Mittel:

$$
c=\frac{\sum_{i,j}B_{ij}}{\sum_i e_i\widehat\lambda_i\widehat\mu_i},\quad
\widehat m_u=\frac{\sum_{i,j}E_{ij}}{\sum_i N_i},\qquad
\widehat P_i=\widehat\lambda_i(c\widehat\mu_i+\widehat m_u).
$$

Alle Summen zur Schätzung von $`c,\widehat m_u`$ laufen über TRAIN. Aus der Frequenzbalance folgt $`\sum_i e_i\widehat P_i=\sum_{i,j}Y_{ij}`$. Diese konstruktionsbedingte Balance ist kein Prognosegütenachweis. Der gemeinsame Exzess pro Schaden berücksichtigt Unterschiede der Frequenz, aber keine weiteren Unterschiede der Exzesshöhe. Der historische Tarif verwendete stattdessen einen konstanten Zuschlag pro Risikojahr.

**Validierung.** Policenweise TRAIN/TEST-Trennung; Transformationen und Kappung werden auf dem jeweiligen Fit-Bestand gelernt. Für die Auswahl werden fünf TRAIN-Folds genutzt. Der historische Hold-out wurde bereits exploriert. Die Bestätigungsstudie prüft feste Spezifikationen auf neuen Simulationen. Keine zeitliche oder externe Validierung.

![Schadenhäufigkeit nach Fahreralter](figures/01_schadenhaeufigkeit.svg)

Die Grafik zeigt die Punktschätzung und den bekannten Erwartungswert beim veröffentlichten Beispielprofil (Bonus-Malus 100, Dichte 5.000), keine Unsicherheitsintervalle.

## Studie zur Altersstruktur

Ziel ist die Verbesserung des **Verfahrens**, nicht die Übernahme der bekannten Generatorgrenze als feste Regel. Die Kandidatenmenge erweitert die ursprünglichen 21 Spezifikationen je Komponente um sieben binäre Varianten der bisherigen Alterskodierung mit Trennstellen $`t\in\{20,25,30,40,50,60,70\}`$ (Fahreralter $`a\leq t`$ bzw. $`a>t`$). Für diese sieben zusätzlichen Frequenzkandidaten bleiben BM und Dichte enthalten, für Severity ausschließlich die binäre Altersvariable. Die Kandidatenmenge berücksichtigt die vorangegangene Instabilitätsstudie und die Generatorstruktur; sie ist keine blinde oder erschöpfende Suche über alle Partitionen und Merkmalskombinationen. Frequenz und Severity wählen getrennt. Das ursprüngliche Nullmodell bleibt im Kandidatensatz.

Für alle Kandidaten werden dieselben fünf policenweisen TRAIN-Folds genutzt. Policen sind zuvor nach IDpol sortiert. Gruppierungen und Schadenkappung werden auf dem jeweiligen Fit-Fold gelernt; die Gewichte entsprechen der Zahl der Policen bzw. Schäden je Validierungsfold. Die neuen binären Kandidaten sind fest kodiert, der Schnitt wird anhand der CV-Scores gewählt, nicht anhand der Oracle-Werte. Die Matrix-GLMs verwenden die gleiche Modellfamilie, Exposition und analytischen Gewichte wie die Formel-GLMs. Für einen gültigen Kandidaten müssen alle fünf Fits und der Fit auf dem gesamten TRAIN erfolgreich sein. Fehlgeschlagene Kandidaten werden gezählt und ihre Gründe vom Auswahlaufruf zurückgegeben.

Gepaarte Ein-Standardfehler-Heuristik: Für Kandidat $`j`$ und besten Kandidat $`b`$ sei $`d_k`$ die Differenz der mittleren Fold-Deviances im Fold $`k`$. Mit Gewichten $`w_k`$ und $`K=5`$ gilt

$$
\bar d=\frac{\sum_k w_k d_k}{\sum_k w_k},\qquad
z_k=\frac{K w_k(d_k-\bar d)}{\sum_\ell w_\ell},\qquad
\widehat s=\frac{\mathrm{sd}(z_1,\ldots,z_K)}{\sqrt K}.
$$

Zulässig sind Kandidaten mit $`\bar d\leq\widehat s`$ (numerische Toleranz $`10^{-14}`$); gewählt wird die kleinste Parameterzahl, dann niedrigere gepoolte Deviance, dann deterministischer Kandidatenname. Die überlappenden Trainingsfolds machen dies zu einer Heuristik und nicht zu einem Konfidenzintervall oder Test. Das alte CV-Minimum dient als Vergleich; die neue Regel ist separat implementiert und ersetzt die historische Auswahlfunktion noch nicht.

30 neue Bestände mit $`n=6500`$, 20 mit $`n=25000`$; Datenseeds $`5000000+10n+j`$, Split-Seed plus 1.000.000, Fold-Seed gleich Datenseed. Jede Replikation vergleicht alle fünf Methoden auf denselben Policies. Oracle nur zur Bewertung. Historisch verwendet die pauschale Exzessallokation, alle anderen den gemeinsamen Exzess pro erwartetem Schaden. Alle 50 Replikationen liegen vor; ein abgebrochener paralleler Ausführungsversuch wurde vollständig mit geringerer Parallelität wiederholt. Ein Severity-Kandidat wurde in der kleinen Serie ausgeschlossen; kein Frequenzkandidat. Die [Studie mit 900 Replikationen](STUDIENARCHIV.md#bestätigungsstudie) betrifft frühere feste Tarife.

| Verfahren | Median RMSE %, 6.500 | Median RMSE %, 25.000 | Median Parameter, 6.500 | Median Parameter, 25.000 |
|---|---:|---:|---:|---:|
| Historisch | 18,657 | 10,477 | 31 | 31 |
| Feste reduzierte Spezifikation | 14,447 | 7,179 | 18 | 18 |
| CV-Minimum, ursprünglicher Kandidatensatz | 16,337 | 8,932 | 14 | 20 |
| Gepaarte 1-SE, ursprünglicher Kandidatensatz | 17,368 | 9,372 | 10 | 13 |
| Gepaarte 1-SE, erweiterter Kandidatensatz | 9,899 | 5,228 | 6 | 6 |

Gepaarte mittlere RMSE-Differenzen des erweiterten 1-SE-Verfahrens (Prozentpunkte, punktweises approximatives 95-%-t-Intervall, keine Multiplizitätskorrektur):

| Vergleich | 6.500 | 25.000 | Verbesserte Läufe |
|---|---|---|---|
| minus historisch | -8,228 [-9,935; -6,520] | -4,983 [-5,670; -4,296] | 30/30; 20/20 |
| minus fest | -4,669 [-6,150; -3,189] | -2,146 [-2,781; -1,510] | 29/30; 19/20 |
| minus CV-Minimum | -6,215 [-8,053; -4,376] | -3,413 [-4,200; -2,627] | 29/30; 20/20 |
| minus 1-SE ohne Fusion | -7,238 [-8,931; -5,546] | -3,521 [-4,272; -2,770] | 29/30; 20/20 |

Frequenz wählt die Grenze 25 in 29/30 bzw. 20/20 Fällen, sonst in einem kleinen Lauf die acht Altersbänder. Severity bei $`n=6500`$: Grenze 25 in 10 Fällen, Nullmodell in 11, Dichte allein in 3, Grenzen 20, 30, 40 jeweils in 2. Bei $`n=25000`$: Grenze 25 in 18, Grenze 20 in 1, Nullmodell in 1. Die 1-SE-Regel allein verschlechtert hier die mittleren und medianen Fehler; die Kandidatenerweiterung ist entscheidend. Es gibt keine getrennte Bestätigung der 1-SE-Regel mit erweitertem Satz gegen ein CV-Minimum mit erweitertem Satz; die Wirkung beider Änderungen ist daher nicht vollständig faktoriell identifiziert.

Der bereits explorierte Seed 123 wählt für Frequenz $`t=25`$ und für Severity $`t=30`$; 6 GLM-Parameter, relativer Oracle-RMSE rund 11,50 %, statt 14,80 %. Die Alterspartitionen unterscheiden sich; daher folgt $`c=1`$ nicht mehr allgemein. Der Kandidat wurde anschließend in den Tarifrechner integriert und auf Python-/Excel-Konsistenz geprüft (siehe [aktueller Tarifrechner](#aktueller-tarifrechner-und-qualitätssicherung)). Der frühere Rechner mit 18 Parametern bleibt als Referenz erhalten. Die Resultate zeigen einen Vorteil unter dem bekannten Generator und neuen Zufallsziehungen, nicht eine generische Überlegenheit in realen Daten. Es wurden 50 statt weiterer 900 Replikationen gewählt; die gepaarten Intervalle sind entsprechend weniger präzise. Keine Aussagen über 100.000 Policen in dieser Studie.

Die 250 aggregierten Studienzeilen sind als [CSV](figures/age_study_runs.csv) verfügbar; Ausführungsdetails stehen unter [Reproduktion](REPRODUKTION.md).

## Aktueller Tarifrechner und Qualitätssicherung

Der Standardlauf `python -m src.demo --output results/selected` verwendet das erweiterte Auswahlverfahren aus der Studie zur Altersstruktur. `--fixed` reproduziert den festen 18-Parameter-Tarif, `--legacy --cv` den historischen Snapshot. `src.selected_tariff` benötigt keine Formel-GLM-Tariftabelle: Die Koeffizienten der ausgewählten Matrix-GLMs werden in Basiswerte und multiplikative Relativitäten überführt. Eine gemeinsame Alterspartition ist die Vereinigung der in Frequenz und Severity verwendeten Grenzen. Nicht ausgewählte Merkmale erhalten Faktor 1; ausgewählte zusätzliche Kategorien werden als separate Eingabefelder ausgegeben. Die Kategorien sind bereits aufbereitete Tarifklassen; unbekannte Klassen werden vom Export-Prädiktor abgewiesen.

Für Seed 123 gilt:

| Parameter | Wert |
|---|---:|
| Basisfrequenz (18–25, BM 100, Dichte 100) | 0,3343504824 |
| Frequenzfaktor ab 26 | 0,4761042571 |
| Frequenzfaktor BM +10 | 1,0325280571 |
| Frequenzfaktor Dichteverdopplung | 1,0430690457 |
| Gekappte Basisschadenhöhe (18–30) | 4339,1997113 |
| Severity-Faktor ab 31 | 0,8315082191 |
| Kalibrierungsfaktor des gekappten Schadenbedarfs | 1,0005470775 |
| Exzess je Schaden | 626,4096382 |

Mit unterschiedlichen Alterspartitionen ist die für die feste Spezifikation hergeleitete Identität $`c=1`$ nicht mehr garantiert. Der allgemeine Kalibrierungsquotient ist erforderlich. Die aggregierte TRAIN-Balance bleibt erhalten. Der neue Tarif benötigt im Beispiel sechs GLM-Parameter; relativer TEST-RMSE 0,1149669113, A/E 0,7564976587, Poisson-Deviance 0,5482190084, Tweedie-Deviance 148,1304155. Die historische Stichprobe ist exploriert, die 900-Replikationen-Studie betrifft frühere feste Spezifikationen; der neue Algorithmus wurde in der begrenzten 50-Replikationen-Studie untersucht.

Die exportierten Faktoren werden gegen die GLM-Prognosen geprüft. Die nominalen Wald-Intervalle stehen separat als CSV bereit; sie berücksichtigen weder die Modellwahl noch die Kappungsschätzung oder die Unsicherheit des Großschadenzuschlags. Der Dichtekoeffizient bezieht sich auf eine Einheit $`\log(d/100)`$ (Dichte $`d`$), der Tariffaktor auf eine Verdopplung.

### Einordnung des Beispielbestands

In einer ergänzenden Nachrechnung (siehe [Reproduktion](TECHNISCHER_ANHANG.md#weitere-prüfungen)) lag im historischen TEST A/E auch unter Verwendung der wahren Mittelwertfunktion des Generators bei rund 0,832. Der geschätzte Tarif ergibt 0,7565. Beide Werte sind angesichts seltener Großschäden mit erheblicher Stichprobenstreuung behaftet; die Differenz zwischen beiden Kennzahlen ist vom zufälligen Schadenaufwand zu unterscheiden. Die Nachrechnung ist keine externe Validierung.

Das bisherige Referenzprofil mit Dichte 100 liegt am Rand der simulierten Dichteverteilung (in der ergänzenden Auswertung nur 0,85 % der Policen mit Dichte höchstens 100). Bei Alter 35, BM 100 und Dichte 5.000 ergeben die veröffentlichten Koeffizienten einen jährlichen Schadenbedarf von 855,59 EUR gegenüber dem bekannten Erwartungswert 815,61 EUR. Das Beispiel bei Dichte 100 bleibt in den unveränderten Ergebnisdateien erhalten. Die zweistufige Frequenzstruktur verursacht einen abrupten Prämiensprung bei Alter 25/26; vor einer realen Tarifeinführung wären Glättung und eine fachliche sowie kaufmännische Prüfung notwendig.

## Aufbereitung des aktuellen Tarifrechners

Die deutschsprachige Arbeitsmappe für den Beispielbestand umfasst eine Eingabemaske, zehn Risikoprofile, zwei Alterskurven, die Tariffaktoren, Erläuterungen und einen sichtbaren Rechenweg. Die Berechnung verwendet native Excel-Formeln; Python ist nur für die Übernahme der neu geschätzten Modellwerte erforderlich. Der Vorlagenexport in `src/tariff_workbook.py` verwendet die veröffentlichte Arbeitsmappe in `tariff/` als Layout- und Formelvorlage und überschreibt die geschätzten Parameter, Relativitäten, GLM-Koeffizienten und fitabhängigen Erläuterungen. Es ist keine zusätzliche Excel-Bibliothek erforderlich. Die Vorlage ist auf die Merkmalsstruktur des Beispielbestands und die Altersgrenzen 25 und 30 zugeschnitten; bei abweichenden ausgewählten Modellen bleibt der bisherige generische Export verfügbar. Die historischen Arbeitsmappen bleiben unverändert.

Die Arbeitsmappe verwendet Excel-Formeln, die beim Öffnen neu berechnet werden. Hinweise zur technischen Prüfung und Reproduktion stehen in [Reproduktion](REPRODUKTION.md).

## Literaturhinweise

- Klugman, S. A., Panjer, H. H. und Willmot, G. E. (2019): [Loss Models: From Data to Decisions](https://www.wiley.com/en-us/loss-models-from-data-to-decisions-5th-edition-p-9781119523789), 5. Auflage, Wiley.
- Goldburd et al.: [Generalized Linear Models for Insurance Rating](https://www.casact.org/monograph/cas-monograph-no-5).
- Noll, Salzmann und Wüthrich: [Case Study: French Motor Third-Party Liability Claims](https://doi.org/10.2139/ssrn.3164764).
