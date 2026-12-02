import pandas as pd
import numpy as np
from pathlib import Path

# ==========================================
# B13: DETERMINISTA CON AJUSTE POR MOVILIDAD
# Coherente con A30 Tabla 8 + heterogeneidad territorial
# ==========================================
PROYECTO_ROOT = Path(__file__).resolve().parent.parent
DIR_PROCESSED = PROYECTO_ROOT / 'data' / 'processed'

print("🔄 16: Determinista con ajuste por movilidad...")

# 1. Cargar CNPV 2025
cnpv = pd.read_csv(DIR_PROCESSED / '14_CNPV_CDMX_AGEBS_2025.csv', low_memory=False)
print(f"   ✅ CNPV 2025: {len(cnpv):,} AGEBs")

# 2. Parámetros base (A30 Tabla 8)
INTENSIDAD_BASE = {'DISC': 32.5, '0A5': 45.6, '6A17': 20.4, '60MAS': 11.1}
COB_ATENDIBLE = {'DISC': 0.233, '0A5': 0.023, '6A17': 0.000, '60MAS': 0.000}
TASA_NEC = {'DISC': 1.00, '0A5': 1.00, '6A17': 0.60, '60MAS': 0.45}
COSTO_HORA = 53.40
TASA_DISP_NPEA_F = 0.507

# Factor de ajuste por movilidad (α)
# Interpretación: AGEBs con 100% sin auto/moto tienen 30% más intensidad
ALPHA_MOVILIDAD = 0.30

# 3. Calcular proporción de hogares sin auto/moto por AGEB
total_hog_2025 = cnpv['TOTHOG_2025'].fillna(1).replace(0, 1)
cnpv['PROP_SIN_AUTO_MOTO'] = cnpv['VPH_NDACMM'].fillna(0) / total_hog_2025

# 4. Población receptora por grupo
cnpv['POB_DISC'] = cnpv['PCON_DISC'].fillna(0).astype(int)
pob_0_14 = (cnpv['POB0_14_F'].fillna(0) + cnpv['POB0_14_M'].fillna(0)).astype(int)
cnpv['POB_0A5'] = (pob_0_14 * 0.35).round().astype(int)
cnpv['POB_6A17'] = ((pob_0_14 * 0.65) + cnpv['P_15A17'].fillna(0)).round().astype(int)
cnpv['POB_60MAS'] = cnpv['P_60YMAS_2025'].fillna(0).astype(int)

# 5. Brecha por grupo con ajuste por movilidad
print("\n📉 Calculando brecha con ajuste por movilidad...")
cnpv['BRECHA_HORAS'] = 0.0
for g in ['DISC', '0A5', '6A17', '60MAS']:
    pob = cnpv[f'POB_{g}']
    nec = pob * TASA_NEC[g]
    brecha_pers = nec * (1 - COB_ATENDIBLE[g])
    
    # Intensidad ajustada por movilidad
    intensidad_ajustada = INTENSIDAD_BASE[g] * (1 + ALPHA_MOVILIDAD * cnpv['PROP_SIN_AUTO_MOTO'])
    
    brecha_h = brecha_pers * intensidad_ajustada
    cnpv[f'BRECHA_H_{g}'] = brecha_h
    cnpv['BRECHA_HORAS'] += brecha_h

cnpv['BRECHA_MXN_ANUAL'] = cnpv['BRECHA_HORAS'] * 52 * COSTO_HORA

# 6. Población potencial y score
cnpv['POB_POTENCIAL'] = (cnpv['PE_INAC_F'].fillna(0) * TASA_DISP_NPEA_F).round().astype(int)
cnpv['SCORE_PRIORIDAD'] = cnpv['BRECHA_MXN_ANUAL'] * cnpv['POB_POTENCIAL']

# 7. Guardar
cols = ['ENTIDAD','NOM_MUN','AGEB','TOTHOG_2025',
        'POB_DISC','POB_0A5','POB_6A17','POB_60MAS',
        'PROP_SIN_AUTO_MOTO',
        'BRECHA_H_DISC','BRECHA_H_0A5','BRECHA_H_6A17','BRECHA_H_60MAS',
        'BRECHA_HORAS','BRECHA_MXN_ANUAL',
        'PE_INAC_F','POB_POTENCIAL','SCORE_PRIORIDAD']
cnpv[cols].to_csv(DIR_PROCESSED / '16_Determinista_Movilidad_AGEb.csv',
                  index=False, encoding='utf-8-sig')

# 8. Validación
print("\n" + "="*70)
print("📊 RESUMEN B13: DETERMINISTA CON AJUSTE POR MOVILIDAD")
print("="*70)
print(f"📍 AGEBs procesadas: {len(cnpv):,}")
print(f"💰 Brecha monetaria TOTAL CDMX: ${cnpv['BRECHA_MXN_ANUAL'].sum():,.0f}")
print(f"🎯 Referencia A30 Tabla 8:      $170,792,370,196")
diff_pct = abs(cnpv['BRECHA_MXN_ANUAL'].sum() - 170_792_370_196) / 170_792_370_196 * 100
print(f"📐 Diferencia vs A30: {diff_pct:.2f}% (ajuste por movilidad: +{ALPHA_MOVILIDAD*100:.0f}%)")
print(f"🎓 Población potencial TOTAL: {cnpv['POB_POTENCIAL'].sum():,.0f}")
print(f"\n🏆 Top 10 AGEBs por SCORE de prioridad:")
top = cnpv.nlargest(10,'SCORE_PRIORIDAD')[['NOM_MUN','AGEB','BRECHA_MXN_ANUAL','POB_POTENCIAL','PROP_SIN_AUTO_MOTO','SCORE_PRIORIDAD']]
print(top.to_string(index=False))
print("="*70)
print("\n✅ B13 completado. Listo para B14 (Impacto SEBIEN).")