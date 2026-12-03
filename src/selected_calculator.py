"""Formula workbook for the actual selected tariff; no hidden model assumptions."""
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.workbook.defined_name import DefinedName


def build_selected_calculator(tariff, meta, dest, seed, n):
    wb = Workbook()
    ws = wb.active
    ws.title = 'Calculator'
    factors = wb.create_sheet('Factors')
    factors.append(['Feature', 'Level / lower age', 'Frequency factor', 'Severity factor'])
    spans = {}
    for feature, group in tariff.groupby('feature', sort=False):
        start = factors.max_row+1
        for row in group.itertuples(index=False, name=None):
            factors.append(list(row))
            if isinstance(row[1], str):
                factors.cell(factors.max_row, 2).number_format = '@'
        spans[feature] = (start, factors.max_row)
    ws.append(['Synthetic motor liability | selected GLMs'])
    ws.append(['Illustration only; not an insurance quote.'])
    ws.append(['Risk input', 'Value', 'Frequency factor', 'Severity factor'])
    ws.append(['Driver age (18–79)', 35])
    ws.append(['Bonus-Malus (50–160; cap 150)', 100])
    ws.append(['Density (5–9999 per km²)', 100])
    ws.append(['Exposure (0 < years ≤ 1)', 1])
    inputs = {'DrivAge': 4, 'BonusMalusStep': 5, 'logDensityCentered': 6}
    guards = ['ISNUMBER(B4)', 'B4=INT(B4)', 'B4>=18', 'B4<=79', 'ISNUMBER(B5)', 'B5>=50', 'B5<=160',
              'ISNUMBER(B6)', 'B6>=5', 'B6<=9999', 'ISNUMBER(B7)', 'B7>0', 'B7<=1']
    for feature, (start, end) in spans.items():
        if feature in inputs:
            continue
        row = ws.max_row+1
        inputs[feature] = row
        ws.append([feature, factors.cell(start, 2).value])
        ws.cell(row, 2).number_format = '@'
        guards.append('OR('+','.join(f'EXACT(B{row},Factors!B{i})' for i in range(start, end+1))+')')
        name = f'Options_{feature}'
        wb.defined_names.add(DefinedName(name, attr_text=f"'Factors'!$B${start}:$B${end}"))
        dv = DataValidation(type='list', formula1=f'={name}', showErrorMessage=True, errorStyle='stop')
        ws.add_data_validation(dv); dv.add(ws.cell(row, 2))
    for row, kind, low, high in [(4,'whole',18,79),(5,'decimal',50,160),(6,'decimal',5,9999)]:
        dv = DataValidation(type=kind, operator='between', formula1=low, formula2=high, showErrorMessage=True, errorStyle='stop')
        ws.add_data_validation(dv); dv.add(ws.cell(row, 2))
    dv = DataValidation(type='custom', formula1='AND(ISNUMBER(B7),B7>0,B7<=1)', showErrorMessage=True, errorStyle='stop')
    ws.add_data_validation(dv); dv.add(ws['B7'])
    status = ws.max_row+1
    ws.append(['Input status', '=IFERROR(IF(AND('+','.join(guards)+'),"OK","Invalid input"),"Invalid input")'])
    applied = status+1
    ws.append(['Applied Bonus-Malus', f'=IF(B{status}="OK",MIN(B5,150),NA())'])
    for feature, row in inputs.items():
        start, end = spans[feature]
        for j, letter in enumerate(('C','D'), 2):
            if feature == 'BonusMalusStep':
                expression = f'Factors!{letter}{start}^((B{applied}-100)/10)'
            elif feature == 'logDensityCentered':
                expression = f'Factors!{letter}{start}^(LN(B6/100)/LN(2))'
            else:
                expression = f'VLOOKUP(B{row},Factors!$B${start}:$D${end},{j},{"TRUE" if feature == "DrivAge" else "FALSE"})'
            ws[f'{letter}{row}'] = f'=IF($B${status}="OK",{expression},NA())'
    ws.append([])
    ws.append(['Model output', 'Value', 'Unit'])
    header = ws.max_row
    rows = {}
    def add(key, label, value, unit=''):
        rows[key] = ws.max_row+1
        ws.append([label, value, unit])
    add('base_f','Base frequency',meta['base_frequency'],'Claims/year')
    add('base_s','Base capped severity',meta['base_severity'],'EUR/claim')
    add('c','Body calibration',meta['calibration_body'])
    add('m','Mean excess',meta['excess_per_claim'],'EUR/claim')
    def ref(key):
        return f'B{rows[key]}'
    def product(letter):
        return '*'.join(f'{letter}{r}' for r in inputs.values())
    add('rate','Annual frequency',f'={ref("base_f")}*{product("C")}','Claims/year')
    add('mean','Capped mean severity',f'={ref("base_s")}*{product("D")}','EUR/claim')
    add('body','Annual body',f'={ref("rate")}*{ref("mean")}*{ref("c")}','EUR/year')
    add('tail','Annual tail',f'={ref("rate")}*{ref("m")}','EUR/year')
    add('premium','Annual pure premium',f'={ref("body")}+{ref("tail")}','EUR/year')
    add('loss','Expected loss',f'=B7*{ref("premium")}','EUR')
    ws.append([])
    for label, value in [('Frequency age cut',meta['frequency_cut']),('Severity age cut',meta['severity_cut']),
                         ('Claim cap (TRAIN)',meta['cap']),('Cap quantile',meta['quantile']),
                         ('Training claims',meta['train_claims']),('Simulation seed',seed),('Generated policies',n),('Model',meta['model'])]:
        ws.append([label, value if value is not None else 'No binary cut'])
    for row in (1,2):
        ws.merge_cells(start_row=row,start_column=1,end_row=row,end_column=4)
    for row in (1,3,header,rows['premium']):
        for cell in ws[row]:
            cell.fill = PatternFill('solid',fgColor='173B56'); cell.font = Font(bold=True,color='FFFFFF')
    for row in range(4,status):
        ws.cell(row,2).fill = PatternFill('solid',fgColor='FFF2CC')
        for col in (3,4):
            ws.cell(row,col).number_format = '0.000000'
    for key, row in rows.items():
        ws.cell(row,2).number_format = '0.000000' if key in ('base_f','c','rate') else '#,##0.00'
    for col,width in [('A',34),('B',24),('C',23),('D',23)]:
        ws.column_dimensions[col].width=width
        factors.column_dimensions[col].width=width
    for cell in factors[1]:
        cell.fill = PatternFill('solid',fgColor='173B56'); cell.font = Font(bold=True,color='FFFFFF')
    ws.freeze_panes='B4'
    wb.save(dest)
