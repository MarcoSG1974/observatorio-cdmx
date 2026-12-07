import pandas as pd
import numpy as np
from pathlib import Path

# ==========================================
# B13 v2: DETERMINISTA CON AJUSTE DE MOVILIDAD (3 NIVELES)
# Integra: PROP_AUTOM, PROP_MOTO, PROP_SIN_AUTO_MOTO
# ==========================================
PROYECTO_ROOT = Path(__file__).resolve().parent.parent
DIR_PROCESSED = PROYECTO_ROOT / 'data' / 'processed'

print("🔄 B13 v2: Determinista con ajuste de movilidad (3 niveles)...")

# 1. Cargar CNPV 2025
cnpv = pd.read_csv(DIR_PROCESSED / '14_CNPV_CDMX_AGEBS_2025.csv', low_memory=False)
print(f"   ✅ CNPV 2025: {len(cnpv):,} AGEBs")

# 2. Parámetros base (A30 Tabla 8)
INTENSIDAD_BASE = {'DISC': 32.5, '0A5': 45.6, '6A17': 20.4, '60MAS': 11.1}
COB_ATENDIBLE   = {'DISC': 0.233, '0A5': 0.023, '6A17': 0.000, '60MAS': 0.000}
TASA_NEC        = {'DISC': 1.00, '0A5': 1.00, '6A17': 0.60, '60MAS': 0.45}
COSTO_HORA      = 53.40
TASA_DISP_NPEA_F = 0.507

# 3. COEFICIENTES DE MOVILIDAD (3 niveles)
ALPHA_AUTOM = -0.15   # Efecto protector: más auto, menos intensidad
ALPHA_MOTO  = -0.05   # Efecto protector leve: más moto, menos intensidad
ALPHA_SIN   = +0.30   # Efecto penalizador: sin transporte, más intensidad

# 4. Construir proporciones de movilidad por AGEB
total_hog_2025 = cnpv['TOTHOG_2025'].fillna(1).replace(0, 1)

cnpv['PROP_AUTOM'] = cnpv['VPH_AUTOM'].fillna(0) / total_hog_2025
cnpv['PROP_MOTO']  = cnpv['VPH_MOTO'].fillna(0) / total_hog_2025

# VPH_NDACMM ya existe como variable oficial INEGI
if 'VPH_NDACMM' in cnpv.columns:
    cnpv['PROP_SIN_AUTO_MOTO'] = cnpv['VPH_NDACMM'].fillna(0) / total_hog_2025
else:
    # Fallback: construir si no existe
    cnpv['PROP_SIN_AUTO_MOTO'] = 1 - np.maximum(cnpv['PROP_AUTOM'], cnpv['PROP_MOTO'])

# 5. Factor de ajuste de movilidad (combinación de 3 variables)
cnpv['FACTOR_MOVILIDAD'] = (
    1 + 
    ALPHA_AUTOM * cnpv['PROP_AUTOM'] + 
    ALPHA_MOTO  * cnpv['PROP_MOTO'] + 
    ALPHA_SIN   * cnpv['PROP_SIN_AUTO_MOTO']
)

print(f"\n🚗 Estadísticas de movilidad:")
print(f"   • PROP_AUTOM: media={cnpv['PROP_AUTOM'].mean():.3f}, std={cnpv['PROP_AUTOM'].std():.3f}")
print(f"   • PROP_MOTO:  media={cnpv['PROP_MOTO'].mean():.3f}, std={cnpv['PROP_MOTO'].std():.3f}")
print(f"   • PROP_SIN:   media={cnpv['PROP_SIN_AUTO_MOTO'].mean():.3f}, std={cnpv['PROP_SIN_AUTO_MOTO'].std():.3f}")
print(f"   • FACTOR_MOVILIDAD: media={cnpv['FACTOR_MOVILIDAD'].mean():.3f}, "
      f"min={cnpv['FACTOR_MOVILIDAD'].min():.3f}, max={cnpv['FACTOR_MOVILIDAD'].max():.3f}")

# 6. Población receptora por grupo
cnpv['POB_DISC'] = cnpv['PCON_DISC'].fillna(0).astype(int)
pob_0_14 = (cnpv['POB0_14_F'].fillna(0) + cnpv['POB0_14_M'].fillna(0)).astype(int)
cnpv['POB_0A5'] = (pob_0_14 * 0.35).round().astype(int)
cnpv['POB_6A17'] = ((pob_0_14 * 0.65) + cnpv['P_15A17'].fillna(0)).round().astype(int)
cnpv['POB_60MAS'] = cnpv['P_60YMAS_2025'].fillna(0).astype(int)

# 7. Brecha por grupo con ajuste de movilidad (3 niveles)
print("\n📉 Calculando brecha con ajuste de movilidad (3 niveles)...")
cnpv['BRECHA_HORAS'] = 0.0
for g in ['DISC', '0A5', '6A17', '60MAS']:
    pob = cnpv[f'POB_{g}']
    nec = pob * TASA_NEC[g]
    brecha_pers = nec * (1 - COB_ATENDIBLE[g])
    
    # Intensidad ajustada por movilidad
    intensidad_ajustada = INTENSIDAD_BASE[g] * cnpv['FACTOR_MOVILIDAD']
    
    brecha_h = brecha_pers * intensidad_ajustada
    cnpv[f'BRECHA_H_{g}'] = brecha_h
    cnpv['BRECHA_HORAS'] += brecha_h

cnpv['BRECHA_MXN_ANUAL'] = cnpv['BRECHA_HORAS'] * 52 * COSTO_HORA

# 8. Población potencial y score
cnpv['POB_POTENCIAL'] = (cnpv['PE_INAC_F'].fillna(0) * TASA_DISP_NPEA_F).round().astype(int)
cnpv['SCORE_PRIORIDAD'] = cnpv['BRECHA_MXN_ANUAL'] * cnpv['POB_POTENCIAL']

# 9. Guardar
cols = ['ENTIDAD','NOM_MUN','AGEB','TOTHOG_2025',
        'POB_DISC','POB_0A5','POB_6A17','POB_60MAS',
        'PROP_AUTOM','PROP_MOTO','PROP_SIN_AUTO_MOTO','FACTOR_MOVILIDAD',
        'BRECHA_H_DISC','BRECHA_H_0A5','BRECHA_H_6A17','BRECHA_H_60MAS',
        'BRECHA_HORAS','BRECHA_MXN_ANUAL',
        'PE_INAC_F','POB_POTENCIAL','SCORE_PRIORIDAD']
cnpv[cols].to_csv(DIR_PROCESSED / '16_Determinista_Movilidad_AGEB.csv',
                  index=False, encoding='utf-8-sig')

# 10. Validación
print("\n" + "="*70)
print("📊 RESUMEN B13 v2: DETERMINISTA CON MOVILIDAD (3 NIVELES)")
print("="*70)
print(f"📍 AGEBs procesadas: {len(cnpv):,}")
print(f"💰 Brecha monetaria TOTAL CDMX: ${cnpv['BRECHA_MXN_ANUAL'].sum():,.0f}")
print(f"🎯 Referencia A30 Tabla 8:      $170,792,370,196")
diff_pct = abs(cnpv['BRECHA_MXN_ANUAL'].sum() - 170_792_370_196) / 170_792_370_196 * 100
print(f"📐 Diferencia vs A30: {diff_pct:.2f}%")
print(f"🎓 Población potencial TOTAL: {cnpv['POB_POTENCIAL'].sum():,.0f}")

# Comparación con v1
print(f"\n🔄 Comparación v1 vs v2:")
print(f"   v1 (solo sin auto/moto):   $197,650,369,189")
print(f"   v2 (3 niveles movilidad):  ${cnpv['BRECHA_MXN_ANUAL'].sum():,.0f}")
print(f"   Diferencia v1→v2:          ${cnpv['BRECHA_MXN_ANUAL'].sum() - 197_650_369_189:,.0f}")

# Top 10 con las nuevas variables
print(f"\n🏆 Top 10 AGEBs por SCORE de prioridad:")
top = cnpv.nlargest(10,'SCORE_PRIORIDAD')[
    ['NOM_MUN','AGEB','BRECHA_MXN_ANUAL','POB_POTENCIAL',
     'PROP_AUTOM','PROP_MOTO','PROP_SIN_AUTO_MOTO','FACTOR_MOVILIDAD','SCORE_PRIORIDAD']
]
print(top.to_string(index=False))

# Resumen por alcaldía
print("\n🗺️  Resumen por alcaldía (Top 10):")
resumen_alc = cnpv.groupby('NOM_MUN').agg({
    'BRECHA_MXN_ANUAL': 'sum',
    'POB_POTENCIAL': 'sum',
    'PROP_AUTOM': 'mean',
    'PROP_MOTO': 'mean',
    'PROP_SIN_AUTO_MOTO': 'mean',
    'FACTOR_MOVILIDAD': 'mean'
}).round(3).sort_values('BRECHA_MXN_ANUAL', ascending=False)
print(resumen_alc.head(10).to_string())

print("="*70)
print("\n✅ B13 v2 completado. Listo para B14 (Impacto SEBIEN).")