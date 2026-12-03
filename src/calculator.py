"""Formula-based workbook using synthetic fitted tariff factors only."""
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.utils import get_column_letter
from openpyxl.workbook.defined_name import DefinedName
from .prepare import CATEGORICAL

def display_label(feature, level):
    """Unambiguous text labels for Excel; model category names stay unchanged."""
    level = str(level)
    if feature in ("DrivAgeBand", "VehAgeBand"):
        return f"{level} Jahre"
    if feature == "VehPowerBand":
        return f"Klasse {level}"
    return level


def build_calculator(tariff, meta, dest):
    wb = Workbook()
    ws = wb.active
    ws.title = "Calculator"
    factors = wb.create_sheet("Factors")
    factors.append(["Key", "Combined factor"])
    choices = wb.create_sheet("Choices")
    for r in tariff.itertuples():
        if r.merkmal not in ("Basis", "Großschaden"):
            factors.append([f"{r.merkmal}|{display_label(r.merkmal, r.klasse)}", float(r.kombinierter_faktor)])
    ws.append(["SYNTHETIC DEMO — not an insurance quote"])
    ws.append(["Select fitted categories; currency units are simulated."])
    ws.append(["Input", "Value", "Factor"])
    for i, col in enumerate(CATEGORICAL, start=4):
        ws.cell(i, 1, col)
        entry = ws.cell(i, 2, display_label(col, meta["references"][col]))
        entry.number_format = "@"
        ws.cell(i, 3, f'=VLOOKUP(A{i}&"|"&B{i},Factors!$A$2:$B${factors.max_row},2,FALSE)')
        levels = [display_label(col, level)
                  for level in tariff.loc[tariff.merkmal == col, "klasse"]]
        choice_col = i - 3
        choices.cell(1, choice_col, col)
        for row, label in enumerate(levels, start=2):
            choices.cell(row, choice_col, label).number_format = "@"
        letter = get_column_letter(choice_col)
        name = f"Options_{col}"
        wb.defined_names.add(DefinedName(
            name, attr_text=f"'Choices'!${letter}$2:${letter}${len(levels)+1}"))
        dv = DataValidation(type="list", formula1=f"={name}")
        dv.errorTitle = "Invalid category"; dv.error = "Select a listed class."
        dv.showErrorMessage = True; dv.errorStyle = "stop"
        ws.add_data_validation(dv); dv.add(entry)
    choices.sheet_state = "hidden"
    ws["A10"] = "Bonus-Malus"; ws["B10"] = 100
    ws["C10"] = f'=VLOOKUP("BonusMalusStep|je +10 BonusMalus",Factors!$A$2:$B${factors.max_row},2,FALSE)^((MIN(MAX(B10,50),150)-100)/10)'
    ws["A11"] = "Density"; ws["B11"] = 100
    ws["C11"] = f'=VLOOKUP("logDensityCentered|bei Dichteverdopplung",Factors!$A$2:$B${factors.max_row},2,FALSE)^(LN(MAX(B11,1)/100)/LN(2))'
    ws["A12"] = "Exposure (years)"; ws["B12"] = 1
    for cell, lower, upper in [("B12",0,1),("B11",1,1e9),("B10",0,1e6)]:
        dv = DataValidation(type="decimal", operator="between", formula1=lower, formula2=upper)
        dv.showErrorMessage = True; dv.errorStyle = "stop"; ws.add_data_validation(dv); dv.add(ws[cell])
    ws["A14"] = "Calibrated base body"; ws["B14"] = meta["base_body_eur"]
    ws["A15"] = "Annual body"; ws["B15"] = "=B14*PRODUCT(C4:C11)"
    ws["A16"] = "Annual tail"; ws["B16"] = meta["tail_surcharge_eur"]
    ws["A17"] = "Annual pure premium"; ws["B17"] = "=SUM(B15:B16)"
    ws["A18"] = "Expected loss (exposure)"; ws["B18"] = "=B12*B17"
    ws.merge_cells("A1:C1"); ws.merge_cells("A2:C2")
    for r in (1,3,17):
        for cell in ws[r]:
            cell.fill = PatternFill("solid", fgColor="173B56")
            cell.font = Font(bold=True, color="FFFFFF")
    for r in range(4,13):
        ws.cell(r,2).fill = PatternFill("solid", fgColor="FFF2CC")
        ws.cell(r,3).number_format = "0.0000"
    for r in range(14,19):
        ws.cell(r,2).number_format = "0.00"
    for i,w in enumerate((37,23,18),1):
        ws.column_dimensions[get_column_letter(i)].width = w
    factors.column_dimensions["A"].width = 56
    factors.column_dimensions["B"].width = 20
    ws.freeze_panes = "B4"; factors.freeze_panes = "A2"
    wb.save(dest)


def build_current_calculator(tariff, meta, coefficients, dest, seed, n):
    """Export the reduced model; separate frequency and severity factors."""
    wb = Workbook()
    ws = wb.active
    ws.title = 'Calculator'
    factors = wb.create_sheet('Factors')
    factors.append(['Age band', 'Frequency factor', 'Severity factor'])
    ages = tariff.loc[tariff.merkmal == 'DrivAgeBand']
    for row in ages.itertuples():
        factors.append([display_label('DrivAgeBand', row.klasse), row.frequenz_faktor, row.hoehe_faktor])
        factors.cell(factors.max_row, 1).number_format = '@'
    end = factors.max_row
    factors['E1'], factors['F1'] = 'Frequency term', 'Factor'
    for i, (term, label) in enumerate([('BonusMalusStep', 'Bonus-Malus +10'),
                                       ('logDensityCentered', 'Density x2')], 2):
        factors.cell(i, 5, label)
        factors.cell(i, 6, float(tariff.loc[tariff.merkmal == term, 'frequenz_faktor'].iloc[0]))
    factors['H1'] = 'Nominal Wald intervals (not adjusted for selection or cap)'
    for j, name in enumerate(coefficients.columns, 8):
        factors.cell(2, j, name)
    for i, row in enumerate(coefficients.itertuples(index=False, name=None), 3):
        for j, value in enumerate(row, 8):
            factors.cell(i, j, value)
    ws.append(['Synthetic motor liability — reduced tariff'])
    ws.append(['Illustration only; not an insurance quote.'])
    ws.append(['Input', 'Value', 'Unit / note'])
    ws.append(['Driver age', display_label('DrivAgeBand', meta['age_reference']), 'Select fitted band'])
    ws['B4'].number_format = '@'
    ws.append(['Bonus-Malus', 100, '50–160; capped at 150'])
    ws.append(['Population density', 100, '5–9999 per km²'])
    ws.append(['Exposure', 1, '0 < years ≤ 1'])
    ws.append(['Applied Bonus-Malus', '=MIN(B5,150)', 'Cap visible here'])
    age_match = ','.join(f'B4=Factors!A{i}' for i in range(2, end+1))
    ws.append(['Input status', f'=IF(AND(OR({age_match}),ISNUMBER(B5),B5>=50,B5<=160,ISNUMBER(B6),B6>=5,B6<=9999,ISNUMBER(B7),B7>0,B7<=1),"OK","Invalid input")'])
    ws.append([])
    ws.append(['Model output', 'Value', 'Unit'])
    ws.append(['Base frequency', meta['base_frequency'], 'Claims / year'])
    ws.append(['Annual frequency', f'=IF(B9="OK",B12*VLOOKUP(B4,Factors!$A$2:$C${end},2,FALSE)*Factors!$F$2^((B8-100)/10)*Factors!$F$3^(LN(B6/100)/LN(2)),NA())', 'Claims / year'])
    ws.append(['Capped mean severity', f'=IF(B9="OK",B28*VLOOKUP(B4,Factors!$A$2:$C${end},3,FALSE),NA())', 'EUR / claim'])
    ws.append(['Body calibration', meta['calibration_body'], 'Multiplier'])
    ws.append(['Mean excess', meta['excess_per_claim'], 'EUR / claim'])
    ws.append(['Annual body', '=B13*B14*B15', 'EUR / year'])
    ws.append(['Annual tail', '=B13*B16', 'EUR / year'])
    ws.append(['Annual pure premium', '=SUM(B17:B18)', 'EUR / year'])
    ws.append(['Expected loss', '=B7*B19', 'EUR'])
    ws.append([])
    ws.append(['Claim cap (TRAIN)', meta['cap'], 'EUR / claim'])
    ws.append(['Cap quantile', meta['quantile']])
    ws.append(['Training claims', meta['train_claims']])
    ws.append(['Simulation seed', seed])
    ws.append(['Generated policies', n])
    ws.append(['Model version', 'reduced_per_claim_v1'])
    ws.append(['Base capped severity', meta['base_severity'], 'EUR / claim'])
    wb.defined_names.add(DefinedName('AgeOptions', attr_text=f"'Factors'!$A$2:$A${end}"))
    dv = DataValidation(type='list', formula1='=AgeOptions')
    dv.showErrorMessage = True; dv.errorStyle = 'stop'
    ws.add_data_validation(dv); dv.add(ws['B4'])
    for cell, lower, upper in [('B5', 50, 160), ('B6', 5, 9999)]:
        dv = DataValidation(type='decimal', operator='between', formula1=lower, formula2=upper)
        dv.showErrorMessage = True; dv.errorStyle = 'stop'
        ws.add_data_validation(dv); dv.add(ws[cell])
    dv = DataValidation(type='custom', formula1='AND(ISNUMBER(B7),B7>0,B7<=1)')
    dv.showErrorMessage = True; dv.errorStyle = 'stop'
    ws.add_data_validation(dv); dv.add(ws['B7'])
    for row in (1, 2):
        ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=3)
    for row in (1, 3, 11, 19):
        for cell in ws[row]:
            cell.fill = PatternFill('solid', fgColor='173B56')
            cell.font = Font(bold=True, color='FFFFFF')
    for row in range(4, 8):
        ws.cell(row, 2).fill = PatternFill('solid', fgColor='FFF2CC')
    for row in (12, 13, 15):
        ws.cell(row, 2).number_format = '0.000000'
    for row in (14, 16, 17, 18, 19, 20, 22, 28):
        ws.cell(row, 2).number_format = '#,##0.00'
    ws['B23'].number_format = '0.0%'
    for col, width in [('A', 30), ('B', 25), ('C', 28)]:
        ws.column_dimensions[col].width = width
    for col, width in [('A', 20), ('B', 20), ('C', 20), ('E', 22), ('F', 16), ('H', 20), ('I', 65)]:
        factors.column_dimensions[col].width = width
    ws.freeze_panes = 'B4'
    wb.save(dest)
