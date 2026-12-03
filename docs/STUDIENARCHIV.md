# Studienarchiv

Die folgenden Studien und Tarifstände dokumentieren die vorangegangene Entwicklung. Die Ergebnisse beziehen sich auf die jeweils beschriebenen Spezifikationen und sind keine zusätzliche Bestätigung des aktuellen Tarifs. Zur [aktuellen Methodik](METHODIK.md) und zu den [technischen Nachweisen](TECHNISCHER_ANHANG.md).

## Erste Modellauswahl mit Kreuzvalidierung

Die neue Auswahl in `src/selection.py` vergleicht je Komponente 21 Spezifikationen: Nullmodell, alle einzelnen Merkmale, Teilmengen des Kerns Alter/Bonus-Malus/Dichte, einzelne Ergänzungen zu diesem Kern, die bisherigen Gamma-Kandidaten und das vollständige Modell. Der Kern ist durch die bereits bekannte Simulationsstruktur motiviert; dies ist kein Blindversuch. Die bisherige Altersbandbildung und Bonus-Malus-Kappung bleiben für diesen Vergleich konstant. Die Kappung bei 150 ist eine übernommene Modellkonvention zur Vergleichbarkeit mit den früheren Spezifikationen, keine Eigenschaft des synthetischen Generators.

Fünf identische, policenweise Fit-/Validierungs-Folds werden aus TRAIN gebildet. Gruppierungen, Referenzklassen und 99,5-%-Kappungsbetrag werden im jeweiligen Fit-Fold bestimmt. Die Kandidaten eines Folds nutzen denselben Kappungsbetrag. Frequenz-Scores sind die mittleren Poisson-Deviances für die Schadenanzahl mit prognostizierten Schadenanzahlen $`e_i\widehat\lambda_i`$; für die Schadenhöhe wird die Gamma-Deviance der gekappten Policenmittel mit $`N_i`$ (ClaimNb) gewichtet. Über Folds werden die Scores nach Policenanzahl bzw. Schadenanzahl gepoolt. Die kleinste gepoolte Deviance entscheidet, bei exaktem Gleichstand zuerst die geringere Parameterzahl, dann der Kandidatenname. Ein fehlgeschlagener Fold oder vollständiger TRAIN-Fit macht den Kandidaten unzulässig. AIC auf demselben vollständigen TRAIN dient nur der ergänzenden Diagnose; beim gekappten, gewichteten Gamma-Modell ist er kein exakter Likelihood-Nachweis. Die Auswahl erfolgt separat je Komponente, nicht gemeinsam nach Nettoprämien-Deviance.

Die Gewinner werden auf dem gesamten TRAIN angepasst. Die exportierten 95-%-Wald-Intervalle und p-Werte sind nominal und nicht für Modellselektion, Kappungsschätzung oder Unsicherheit des Großschadenzuschlags korrigiert. Numerische Faktoren beziehen sich auf eine Einheit des jeweiligen transformierten Merkmals, insbesondere eine Einheit `logDensityCentered` (nicht eine Verdopplung).

Die CV-Scores sind Auswahlkriterien, keine unabhängige Bestätigung. Die historische Demo blieb unverändert. Die folgenden Abschnitte dokumentieren weitere Simulationsstudien mit neuen Seeds. Die Kappungs- und Großschadenstrategie wird in einem getrennten Experiment untersucht.

## Großschadenstudie (explorativ)

Für einen TRAIN-basierten Kappungsbetrag $`u`$ sei $`E_{ij}=(Y_{ij}-u)_+`$ der Exzess des einzelnen Schadens. Die Studie vergleicht drei jährliche Großschadenzuschläge:

| Variante | Zuschlag |
|---|---|
| Pauschal | $`\frac{\sum_{i,j}E_{ij}}{\sum_i e_i}`$ |
| Je erwartetem Schaden | $`\widehat\lambda(x)\,m`$ |
| Credibility | $`\widehat\lambda(x)\frac{Nm+km_{\mathrm{ref}}}{N+k}`$ |

Dabei ist $`N=\sum_i N_i`$ die Anzahl der TRAIN-Schäden und $`m=\frac{1}{N}\sum_{i,j}E_{ij}`$ deren mittlerer Exzess einschließlich Nullexzessen. $`m_{\mathrm{ref}}`$ wird für denselben TRAIN-Kappungsbetrag auf einem separat generierten Bestand von 500.000 Policen (Seed 1900) geschätzt. $`k\in\{500,2000,10000\}`$ bezeichnet illustrative, nicht geschätzte Credibility-Gewichte. Für die Sensitivitätsanalyse wird $`m_{\mathrm{ref}}`$ mit 0,5 bzw. 1,5 multipliziert; dabei gilt $`k=2000`$. Die Referenz ist in allen Replikationen identisch und stammt aus derselben synthetischen Verteilung; die Ergebnisse sind bedingt auf diese Referenz. Die geglätteten Varianten erzwingen keine exakte TRAIN-Gesamtschadenbalance.

Die Frequenz- und Severity-Spezifikationen werden aus der vorangegangenen explorativen Auswahl festgehalten und pro Replikation neu geschätzt. Das Kappungsquantil $`q=0{,}995`$ bleibt konstant, der Betrag wird neu auf TRAIN ermittelt. Die Referenzwahrheit wird ausschließlich zur Bewertung benutzt. Für $`Y\sim\mathrm{Gamma}(2,\theta)`$ ist der erwartete Exzess

$$
\mathbb E[(Y-u)_+]=(u+2\theta)\exp(-u/\theta).
$$

Für die Mischung mit Wahrscheinlichkeit 0,002 und Skalierung 70 werden beide Exzessmittel entsprechend gewichtet. Der wahre jährliche Exzess ist die wahre Frequenz multipliziert mit dem bedingten Exzessmittel. Die Studie vergleicht exposuregewichteten RMSE des Großschadenzuschlags in Geldeinheiten und relativen Gesamtprämien-RMSE gegen diese bekannte Wahrheit. Separate Zufallsströme: je Bestandsgröße $`n`$ die Seeds $`10n`$ bis $`10n+59`$, Split-Seed jeweils plus 1.000.000. Der historische Seed 123 wird getrennt dokumentiert, nicht zur Bestätigung verwendet.

Für $`q\in\{0{,}99;\,0{,}995;\,0{,}999\}`$ werden Anzahl und Mittel der Exzesse berichtet. Eine GPD-Anpassung mit fixiertem Ursprung wird nur bei mindestens 100 Exzessen diagnostisch versucht; dieser heuristische Mindestwert garantiert keine Eignung. Bei einem Formparameter $`\xi\geq1`$ ist der angepasste Erwartungswert nicht endlich. Die Gamma-Mischung muss keine GPD an diesen Schwellen sein. GPD-Werte sind keine Kandidaten im Haupttarifvergleich. Der Kappungsbetrag variiert zwischen Replikationen; daher variiert auch der Oracle-Exzess.

## Bestätigungsstudie

Je 300 Replikationen für $`n\in\{6500,25000,100000\}`$. Datenseeds $`2000000+10n+j`$ mit $`j=0,\ldots,299`$, Split-Seed plus 2.000.000. Separater, für alle Replikationen identischer Referenzbestand mit 500.000 Policen und Seed 20.260.001. Die Varianten wurden vor der neuen Auswertung festgelegt: historisches Vollmodell mit pauschalem Großschadenzuschlag (unter korrigierter Vorverarbeitung), reduzierte GLMs mit pauschalem bzw. frequenzabhängigem Großschadenzuschlag, und reduzierte GLMs mit frequenzabhängiger Credibility $`k=2000`$. Der Nulltarif nutzt die TRAIN-Gesamtschadenrate; das Oracle kennt die wahre Mittelwertfunktion. Alle GLMs werden auf TRAIN neu angepasst, aber die Spezifikationen werden nicht erneut per CV ausgewählt. Das Kappungsquantil $`q=0{,}995`$ wird auf TRAIN neu geschätzt. Es werden keine Replikationen wegen ungünstiger Kennzahlen verworfen.

Primärmaß ist der exposuregewichtete RMSE von $`\frac{\widehat P}{P_{\mathrm{oracle}}}-1`$. Pro Replikation werden gepaarte RMSE-Differenzen zum historischen Modell berechnet; das approximative 95-%-t-Intervall betrifft deren Mittelwert über unabhängige simulierte Bestände, bedingt auf den festen Referenzbestand. Die 5–95-%-Quantile für A/E und Gini sind dagegen empirische Streuungsbereiche, keine Konfidenzintervalle für einen festen Parameter. Gini bezeichnet die Konzentration beobachteter Schäden bei aufsteigender prognostizierter Rate; gleiche Prognosen werden zu einer Gruppe zusammengefasst. Tweedie $`p=1{,}5`$ ist ein festes Bewertungsmaß für den Mittelwert, nicht die Behauptung einer Tweedie-Verteilung der simulierten Mischung.

Parameter-Recovery: separate diagnostische GLMs mit bekannter Mittelwertstruktur (Indikator $`\mathbf{1}_{\{a<26\}}`$ für Fahreralter $`a`$, ungekappter BM, $`\log(d/100)`$ für Dichte $`d`$; ungekapptes Severity-Modell mit demselben Altersindikator). Sie sind keine Tarifkandidaten. Die nominalen 95-%-Wald-Intervalle werden gegen die wahren Koeffizienten geprüft. Die ungekappten Schäden folgen einer Gamma-Mischung, nicht einer Gamma-Verteilung; korrekte Mittelwertstruktur garantiert keine exakte Inferenz oder gute endliche Stichproben-Coverage.

500 policenweise Bootstrap-Ziehungen auf dem ersten neuen Hold-out bei $`n=6500`$ (Seed 2.065.000), mit eingefrorenen Fits und gemeinsamen Resamples für die Varianten. Die Perzentilintervalle messen bedingte Hold-out-Stichprobenunsicherheit; sie erfassen weder neues Fit-Risiko noch nicht beobachtete Extremereignisse. Monte-Carlo-Streuung ist hier die ergänzende unbedingte Betrachtung über neue simulierte Bestände, weiterhin bedingt auf den Referenzbestand.

### Ergebnisse der vollständigen Studie

Ausgeführt mit Python 3.13.5, statsmodels 0.14.6, numpy 2.3.5, pandas 2.2.3, scipy 1.17.0, scikit-learn 1.8.0. Studiencode: Commit `3ee1f1e042a53e1e79b3c11f8299905e0f419ea5`. Je Bestandsgröße 300 vollständige Replikationen mit sechs Modellvarianten, insgesamt 5.400 Modellbewertungen und 5.400 diagnostische Parameterschätzungen; die Ergebnisse enthalten keine fehlenden numerischen Modellkennzahlen. Die drei Serien wurden separat ausgeführt.

Median des relativen RMSE des Schadenbedarfs (Prozent):

| Modell | 6.500 | 25.000 | 100.000 |
|---|---:|---:|---:|
| Historisches Vollmodell | 19,244 | 10,260 | 5,901 |
| Reduziert, pauschal | 15,064 | 8,292 | 5,133 |
| Reduziert, pro Schaden | 15,420 | 7,975 | 4,147 |
| Reduziert, Credibility | 13,237 | 7,128 | 3,999 |
| Nullmodell | 26,904 | 27,853 | 28,603 |
| Oracle | 0 | 0 | 0 |

Gepaarte mittlere RMSE-Differenzen in Prozentpunkten (95-%-t-Intervalle, ohne Multiplizitätskorrektur):

| Vergleich (erstes minus zweites Modell) | 6.500 | 25.000 | 100.000 |
|---|---:|---:|---:|
| Pro Schaden − historisch | −3,792 [−4,001; −3,584] | −2,246 [−2,370; −2,122] | −1,836 [−1,934; −1,738] |
| Pro Schaden − pauschal (beide reduziert) | +0,010 [−0,112; +0,133] | −0,449 [−0,561; −0,337] | −1,068 [−1,171; −0,965] |
| Credibility − pro Schaden | −3,006 [−3,483; −2,528] | −1,111 [−1,265; −0,958] | −0,200 [−0,228; −0,173] |

Empirische Coverage der nominalen 95-%-Wald-Intervalle in den diagnostischen Modellen (Prozent):

| Parameter | 6.500 | 25.000 | 100.000 |
|---|---:|---:|---:|
| Frequenz, Intercept | 96,3 | 96,3 | 93,7 |
| Frequenz, jung | 95,7 | 94,7 | 93,3 |
| Frequenz, Bonus-Malus | 94,3 | 96,3 | 96,3 |
| Frequenz, Dichte | 96,7 | 95,7 | 94,3 |
| Ungekappte Severity, Intercept | 69,7 | 86,7 | 96,3 |
| Ungekappte Severity, jung | 89,7 | 93,3 | 96,3 |

Die reduzierte Spezifikation senkt den RMSE im untersuchten Prozess. Die Allokation je Schaden ist beim kleinsten Bestand hinsichtlich der mittleren RMSE-Differenz nahezu gleichauf mit der Pauschale, jedoch in 211 von 300 Läufen schlechter. Bei 25.000 Policen ist sie im Mittel besser und gewinnt 165 von 300 Läufen, bei 100.000 gewinnt sie 255 von 300 Läufen. Sie ist der bevorzugte Entwicklungskandidat ohne zusätzlichen Referenzbestand, wegen ihrer Modellstruktur und dieser Ergebnisse. Die Credibility-Variante ist nur bei plausibel vergleichbarem Referenzbestand eine Alternative; der Vergleich ist bedingt auf einen festen simulierten Referenzbestand. Keine Aussage über reale Tarifierung. Die Auswahl zwischen diesen bereits verglichenen Varianten erfolgt nach Auswertung; eine weitere unabhängige Bestätigung des so gewählten finalen Tarifs ist damit nicht behauptet.

A/E des Pro-Schaden-Modells: empirische 5–95-%-Bereiche [0,694; 1,674], [0,816; 1,244], [0,880; 1,128] bei aufsteigendem n. Der bedingte Bootstrap für den ersten neuen Hold-out mit 6.500 Policen ergibt für A/E des Pro-Schaden-Modells [0,763; 1,066]. Die Coverage der ungekappten Severity ist im kleinen Bestand insbesondere für den Intercept unzureichend. Die Intervalle der gekappten, selektierten Tarifmodelle werden dadurch nicht validiert.

Die Referenzdateien und Prüfsummen sind in [Reproduktion und technische Nachweise](TECHNISCHER_ANHANG.md#referenzdateien-der-studienausführung) dokumentiert.

## Frühere feste Tarifspezifikation und Excel

Der Lauf `python -m src.demo --output results/current --fixed` schätzt die festgelegten reduzierten GLMs mit $`q=0{,}995`$ neu auf TRAIN. Der jährliche Schadenbedarf ist $`\widehat P(x)=\widehat\lambda(x)[c\widehat\mu_u(x)+\widehat m_u]`$, wobei $`\widehat m_u=\frac{\sum_{i,j}E_{ij}}{\sum_i N_i}`$. Wegen der Poisson-Intercept-Score-Gleichung gilt $`\sum_i e_i\widehat\lambda_i=\sum_i N_i`$, sodass sowohl der gekappte Schadenaufwand als auch der Großschadenexzess auf TRAIN in Summe mit den Beobachtungen übereinstimmen. Das ist eine Identität, kein unabhängiger Gütenachweis.

Die historischen Demo-Dateien bleiben erhalten. Seed 123 wird erneut als illustriertes historisches Beispiel berechnet; die TEST-Kennzahlen sind nicht unabhängig von der Entwicklung. Der feste Rechner (Archiv) benötigt Alter, Bonus-Malus, Dichte und Exposure, zeigt die BM-Kappung explizit an und weist Schadenhäufigkeit, Schadenhöhe, gekappten Schadenbedarf und Großschadenzuschlag getrennt aus. Der Eingabebereich folgt dem Generator (BM 50–160, Dichte 5–9999, Exposure $`0<e_i\leq 1`$). Nominale Koeffizientenintervalle sind keine simultanen Tarif- oder Prognoseintervalle. Der Lift-CSV enthält bedingte punktweise exakte Poisson-Intervalle für die beobachteten Frequenzen, keine Fit-Unsicherheit. Der numerische Regressionstest vergleicht ausgewählte Kennzahlen mit eingefrorenen Referenzen; das historische Manifest ist nur eine Integritätsprüfung. Excel-Formelcachewerte sind weiterhin nicht enthalten.

## Referenzartefakte des festen Tarifs

Die aggregierten Ergebnisse des früheren festen Tarifs sind unter [`archive/fixed/`](../archive/fixed/) abgelegt. Die historischen Dateien dienen ausschließlich der Reproduktion. Die technische Prüfung ist separat dokumentiert.

Die Oracle-Profiltabelle setzt Bonus-Malus und Dichte jeweils auf 100 für alle Altersbänder und zeigt jährliche Frequenz, gekappte mittlere Einzelschadenhöhe und Jahresprämie im Vergleich zur bekannten Generatorwahrheit. Die Modellwahrheit ist nur in der Simulation verfügbar. Das positive Prämienniveau dieses konkreten Fits und die Variation zwischen gleichartigen Altersbändern sind zu unterscheiden. Die Lift-Gruppen haben annähernd gleiche Exposure und sind nach geschätzter Frequenz geordnet. Die punktweisen 95-%-Garwood-Intervalle beziehen sich auf die beobachteten Counts unter bedingter Poisson-Annahme, nicht auf Parameterschätz- oder Modellunsicherheit. Die historische Teststichprobe ist bereits exploriert.

## Ergänzende Auswertung der Bestätigungsstudie

Die folgenden Kennzahlen beruhen auf den unveränderten 900 Replikationen der Bestätigungsstudie.

Je Bestandsgröße werden alle 15 ungeordneten Modellpaare mit festgelegter Richtung (erste minus zweite Methode) verglichen. Negative RMSE-Differenzen sprechen für die erste Methode. Die Ausgabe enthält Mittelwert, approximatives punktweises 95-%-t-Intervall (ohne Multiplizitätskorrektur), Median der gepaarten Differenzen, Zahl besserer, gleicher und schlechterer Läufe. Der Anteil besserer Läufe ist Anzahl strikt negativer Differenzen dividiert durch alle Replikationen. Monte-Carlo-Standardfehler der Mediane und der gepaarten Median-Differenzen werden aus 2.000 Bootstrap-Ziehungen der vollständigen Replikationszeilen (Seed 1 pro Bestandsgröße; identische Indizes für alle Modellvarianten; Stichprobenstandardabweichung der Bootstrap-Mediane) geschätzt. Das ist Simulationsunsicherheit, nicht die policenweise Hold-out-Unsicherheit oder die Unsicherheit des Tarifs. Bei einer einzigen Replikation wird keine MC-Unsicherheit geschätzt. Alle Angaben mit Credibility bleiben bedingt auf die feste Referenzziehung.

Median des RMSE in Prozent, Monte-Carlo-Standardfehler in Prozentpunkten in Klammern:

| Modell | 6.500 | 25.000 | 100.000 |
|---|---:|---:|---:|
| Historisch | 19,244 (0,264) | 10,260 (0,188) | 5,901 (0,097) |
| Reduziert, pauschal | 15,064 (0,335) | 8,292 (0,194) | 5,133 (0,079) |
| Reduziert, pro Schaden | 15,420 (0,299) | 7,975 (0,191) | 4,147 (0,086) |
| Reduziert, Credibility | 13,237 (0,222) | 7,128 (0,100) | 3,999 (0,080) |
| Null | 26,904 (0,574) | 27,853 (0,199) | 28,603 (0,152) |
| Oracle | 0 (0) | 0 (0) | 0 (0) |

Gepaarte Median-Differenzen in Prozentpunkten, Monte-Carlo-Standardfehler in Klammern, Anteil strikt besserer Läufe:

| Vergleich | 6.500 | 25.000 | 100.000 |
|---|---|---|---|
| Pro Schaden − historisch | −3,616 (0,095); 298/300 | −2,327 (0,079); 300/300 | −1,956 (0,070); 295/300 |
| Pro Schaden − pauschal | +0,063 (0,026); 89/300 | −0,102 (0,081); 165/300 | −1,101 (0,085); 255/300 |
| Credibility − pro Schaden | −1,909 (0,215); 243/300 | −0,710 (0,065); 243/300 | −0,127 (0,023); 229/300 |

Es gibt keine exakten Gleichstände bei diesen neun Paarvergleichen. Der Median der Differenzen ist nicht die Differenz der Mediane. Beim kleinsten Bestand sind die mittleren RMSE nahezu gleich, obwohl der frequenzabhängige Ansatz meistens etwas schlechter ist; seltenere größere Verbesserungen gleichen die häufigeren Verschlechterungen im Mittel aus. Die Entscheidung für ihn als illustrativen Tarif ist auch strukturell motiviert. Eine ergänzende Auswertung (siehe [Reproduktion](TECHNISCHER_ANHANG.md#weitere-prüfungen)) berichtet für denselben Generator einen nahezu ausfallenden Pro-Schaden-Zuschlag (weniger als 10 % der Wahrheit) in 23 % der kleinen Bestände in der Großschadenstudie. Die Referenzziehung der Credibility-Variante liegt in dieser Auswertung etwa 9 % (Bestätigung) bzw. 16 % (Großschadenstudie) über ihrem analytischen Vergleichswert; diese zusätzliche Unsicherheit ist nicht in den bedingten Intervallen enthalten.

### Instabilität des Auswahlverfahrens

Die ergänzende Untersuchung (siehe [Provenienz der Instabilitätsstudie](TECHNISCHER_ANHANG.md#provenienz-der-instabilitätsstudie)) verwendet Teilmengen der Bestätigungs-Seeds (erste 150 bzw. 40), keine zusätzliche unabhängige Bestätigung der festen Spezifikation. Die Verfahrensfits wurden für die nachfolgende Auswertung nicht erneut ausgeführt.

| Kennzahl | 6.500 | 25.000 |
|---|---:|---:|
| Replikationen | 150 | 40 |
| Beide Gewinner = feste Spezifikation | 3/150 (2 %) | 6/40 (15 %) |
| Severity-Gewinner ohne Alter | 109/150 (72,7 %) | 6/40 (15 %) |
| Verfahren − fest, mittlere RMSE-Differenz (pp) | +2,183 [+1,778; +2,587] | +0,963 [+0,633; +1,292] |
| Verfahren − historisch (pp) | −1,495 [−1,847; −1,144] | −1,100 [−1,438; −0,761] |
| Fest − historisch (pp) | −3,678 [−3,984; −3,372] | −2,062 [−2,387; −1,737] |

Klammern: approximative punktweise 95-%-t-Intervalle der gepaarten Mittelwerte. Das Verfahren ist besser als historisch, aber schlechter als die feste Spezifikation. Die Differenz von 2,183 pp entspricht deskriptiv etwa 59 % der Verbesserung von 3,678 pp; sie identifiziert nicht kausal den Anteil des Generatorwissens. Die Fold-Seed-Untersuchung am unveränderten TRAIN ergab sieben unterschiedliche Severity-Gewinner in 20 Läufen. Das Verfahren ist nicht stabil. Seit der Korrektur der Zeilenreihenfolge werden TRAIN-Policen vor KFold nach IDpol sortiert; dies behebt die Abhängigkeit von der Eingabezeilenfolge, nicht die Instabilität gegenüber anderen Fold-Seeds. Die historischen Verfahrensresultate belegen keine Verbesserung der Auswahlregel durch diese technische Korrektur. Es wird keine neue Spezifikation gewählt.

### Warum der Kalibrierungsfaktor bei der festen Spezifikation gleich 1 ist

Sei $`I_a`$ die Menge der TRAIN-Policen im Altersband $`a`$. Bei einem endlichen regulären Poisson-Fit mit Intercept und Indikatoren aller nichtreferenten Altersbänder liefern die zugehörigen Score-Gleichungen (für das Referenzband durch Subtraktion von der Intercept-Gleichung)

$$
\sum_{i\in I_a}e_i\widehat\lambda_i=\sum_{i\in I_a}N_i.
$$

Im Gamma-Modell mit Log-Link, Schadenanzahlgewichten und ausschließlich denselben Altersbändern ist der Fit innerhalb eines Bandes konstant. Die gewichtete Gamma-Score-Gleichung liefert bei positiver Schadenanzahl im Band

$$
\widehat\mu_a=\frac{\sum_{i\in I_a}N_i\overline B_i}{\sum_{i\in I_a}N_i}.
$$

Daher gilt

$$
\sum_i e_i\widehat\lambda_i\widehat\mu_i
=\sum_a\widehat\mu_a\sum_{i\in I_a}N_i
=\sum_{i,j}B_{ij},
\qquad c=1.
$$

Die Übereinstimmung von geschätztem und beobachtetem gekapptem Schadenaufwand gilt sogar je Altersband. Der im Rechner gezeigte Faktor ist hier nur bis auf Rundungsfehler von 1 verschieden; er bleibt im Code für die allgemeine Kalibrierungsform erhalten. Für andere Merkmalsstrukturen gilt diese Identität nicht automatisch. Der gemeinsame Exzess je Schaden balanciert aggregiert, aber nicht notwendigerweise je Altersband. In einer ergänzenden Nachrechnung (siehe [Reproduktion](TECHNISCHER_ANHANG.md#weitere-prüfungen)) liegt der wahre Exzess bei der Seed-123-Kappung für junge Fahrer bei rund 578 EUR, für ältere bei 486 EUR pro Schaden. Die BM-Kappung unterschätzt bei Bonus-Malus 160 den wahren Frequenzfaktor gegenüber einer ansonsten korrekten ungekapp­ten Spezifikation um $`1-\exp(-0{,}034)\approx3{,}34\,\%`$ (isolierter Kappungseffekt, nicht der Gesamtfehler des Fits).
