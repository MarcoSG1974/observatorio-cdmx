import pandas as pd
import numpy as np
from pathlib import Path

# ==========================================
# B12 v2: PROYECCIÓN CNPV 2020 → 2025 (CONAPO)
#         Con correcciones de unidades, universo y tamaño de hogar
# ==========================================
PROYECTO_ROOT = Path(__file__).resolve().parent.parent
DIR_PROCESSED = PROYECTO_ROOT / 'data' / 'processed'

print("🔄 B11 v2: Proyección de población CDMX 2020 → 2025 (CONAPO)...")

# ------------------------------------------
# 1. CARGAR CNPV 2020 (ya procesado)
# ------------------------------------------
cnpv = pd.read_csv(DIR_PROCESSED / '0_CNPV_CDMX_AGEBS.csv', low_memory=False)
print(f"   ✅ CNPV 2020 cargado: {len(cnpv):,} AGEBs")

# ------------------------------------------
# 2. DATOS CONAPO 2020-2025 (CDMX por alcaldía)
#    ⚠️ CORRECCIÓN 1: Valores en PERSONAS (no en miles)
#    Fuente: CONAPO, Proyecciones de la Población de México 2020-2070
# ------------------------------------------
conapo_alcaldias = {
    'Álvaro Obregón':       (749982,  753128),
    'Azcapotzalco':         (432205,  432541),
    'Benito Juárez':        (414771,  410089),
    'Coyoacán':             (614447,  617443),
    'Cuajimalpa de Morelos':(217686,  233071),
    'Cuauhtémoc':           (545884,  537832),
    'Gustavo A. Madero':    (1164467, 1164829),
    'Iztacalco':            (404695,  402853),
    'Iztapalapa':           (1835486, 1842128),
    'La Magdalena Contreras':(247622, 248611),
    'Miguel Hidalgo':       (414470,  407834),
    'Milpa Alta':           (152409,  157887),
    'Tláhuac':              (392313,  403719),
    'Tlalpan':              (699928,  706866),
    'Venustiano Carranza':  (443704,  435270),
    'Xochimilco':           (442121,  447505),
}

# Estructura etaria CDMX CONAPO 2025 (proporciones)
estructura_2025 = {
    'P_0A2':    0.042,
    'P_3A5':    0.041,
    'P_6A11':   0.110,
    'P_12A14':  0.055,
    'P_15A17':  0.058,
    'P_60YMAS': 0.134,
}

# ------------------------------------------
# 3. CALCULAR TASA DE CRECIMIENTO POR ALCALDÍA
# ------------------------------------------
print("\n📊 Tasas de crecimiento CONAPO 2020-2025 por alcaldía:")
print(f"{'Alcaldía':<30} {'Pob 2020':>12} {'Pob 2025':>12} {'Tasa':>8} {'Δ%':>7}")
print("-"*75)

tasas = {}
for alcaldia, (p20, p25) in conapo_alcaldias.items():
    tasa = p25 / p20
    tasas[alcaldia] = tasa
    delta_pct = 100 * (tasa - 1)
    print(f"{alcaldia:<30} {p20:>12,} {p25:>12,} {tasa:>8.4f} {delta_pct:>+6.2f}%")

tasa_cdmx = sum(p[1] for p in conapo_alcaldias.values()) / sum(p[0] for p in conapo_alcaldias.values())
print(f"\n   📌 Tasa CDMX global: {tasa_cdmx:.4f} ({100*(tasa_cdmx-1):+.2f}%)")

# ------------------------------------------
# 4. APLICAR PROYECCIÓN A NIVEL AGEB
# ------------------------------------------
print("\n🔢 Aplicando proyección a nivel AGEB...")

if 'NOM_MUN' not in cnpv.columns:
    raise ValueError("❌ Columna NOM_MUN no encontrada en CNPV")

cnpv['TASA_CREC'] = cnpv['NOM_MUN'].map(tasas).fillna(tasa_cdmx)

# ⚠️ CORRECCIÓN 2: Usar HOGJEF_F + HOGJEF_M como base (universo del entregable)
cnpv['POB_HOG_2020'] = cnpv['HOGJEF_F'] + cnpv['HOGJEF_M']
cnpv['POB_HOG_2025'] = (cnpv['POB_HOG_2020'] * cnpv['TASA_CREC']).round().astype(int)

# Proyectar población total (POBTOT) también, para referencia
cnpv['POBTOT_2025'] = (cnpv['POBTOT'] * cnpv['TASA_CREC']).round().astype(int)

# ⚠️ CORRECCIÓN 3: Ajuste por reducción de tamaño de hogar
# El tamaño de hogar en CDMX cayó de ~2.6 (2020) a ~2.4 (2025)
# Esto implica que los hogares crecen ~1.5% más rápido que la población
FACTOR_TAM_HOGAR = 1.015
cnpv['TOTHOG_2025'] = (cnpv['TOTHOG'] * cnpv['TASA_CREC'] * FACTOR_TAM_HOGAR).round().astype(int)
cnpv['HOGJEF_F_2025'] = (cnpv['HOGJEF_F'] * cnpv['TASA_CREC'] * FACTOR_TAM_HOGAR).round().astype(int)
cnpv['HOGJEF_M_2025'] = (cnpv['HOGJEF_M'] * cnpv['TASA_CREC'] * FACTOR_TAM_HOGAR).round().astype(int)

# Ajustar estructura etaria según CONAPO 2025
for grupo, prop in estructura_2025.items():
    if grupo in cnpv.columns:
        cnpv[f'{grupo}_2025'] = (cnpv['POBTOT_2025'] * prop).round().astype(int)

# Mantener proporción de sexo original
if 'POBFEM' in cnpv.columns and 'POBMAS' in cnpv.columns:
    cnpv['RATIO_FEM'] = cnpv['POBFEM'] / cnpv['POBTOT'].replace(0, 1)
    cnpv['POBFEM_2025'] = (cnpv['POBTOT_2025'] * cnpv['RATIO_FEM']).round().astype(int)
    cnpv['POBMAS_2025'] = cnpv['POBTOT_2025'] - cnpv['POBFEM_2025']

# ------------------------------------------
# 5. VALIDACIÓN AGREGADA
# ------------------------------------------
print("\n🔍 Validación de proyección:")
pob_hog_2020 = cnpv['POB_HOG_2020'].sum()
pob_hog_2025 = cnpv['POB_HOG_2025'].sum()
pobtot_2020  = cnpv['POBTOT'].sum()
pobtot_2025  = cnpv['POBTOT_2025'].sum()
tothog_2025  = cnpv['TOTHOG_2025'].sum()

print(f"   • Población en hogares 2020 (HOGJEF_F+M): {pob_hog_2020:>14,}")
print(f"   • Población en hogares 2025 (proyectada): {pob_hog_2025:>14,}")
print(f"   • Crecimiento poblacional: {100*(pob_hog_2025/pob_hog_2020 - 1):+.2f}%")
print(f"   • POBTOT 2020 (censal):  {pobtot_2020:>14,}")
print(f"   • POBTOT 2025 (proyectado): {pobtot_2025:>14,}")

# ⚠️ CORRECCIÓN 1 (aplicada): sin *1000
conapo_oficial_2025 = sum(p[1] for p in conapo_alcaldias.values())
diff_vs_conapo = 100 * (pobtot_2025 - conapo_oficial_2025) / conapo_oficial_2025
print(f"   • CONAPO oficial 2025: {conapo_oficial_2025:>14,}")
print(f"   • Diferencia vs CONAPO: {diff_vs_conapo:+.2f}%")

# Validación de hogares
print(f"   • TOTHOG 2020 (censal):  {cnpv['TOTHOG'].sum():>14,}")
print(f"   • TOTHOG 2025 (proyectado + ajuste tamaño): {tothog_2025:>14,}")
print(f"   • Crecimiento de hogares: {100*(tothog_2025/cnpv['TOTHOG'].sum() - 1):+.2f}%")

# ------------------------------------------
# 6. GUARDAR CNPV PROYECTADO
# ------------------------------------------
cnpv.to_csv(DIR_PROCESSED / '14_CNPV_CDMX_AGEBS_2025.csv', 
            index=False, encoding='utf-8-sig')
print(f"\n✅ CNPV proyectado guardado: 14_CNPV_CDMX_AGEBS_2025.csv")

# ------------------------------------------
# 7. RESUMEN EJECUTIVO
# ------------------------------------------
print("\n" + "="*70)
print("📊 RESUMEN DE PROYECCIÓN CDMX 2020 → 2025")
print("="*70)
print(f"📍 AGEBs procesadas: {len(cnpv):,}")
print(f"👥 Población en hogares 2020: {pob_hog_2020:,.0f}")
print(f"👥 Población en hogares 2025: {pob_hog_2025:,.0f}")
print(f"📈 Crecimiento poblacional: {100*(pob_hog_2025/pob_hog_2020 - 1):+.2f}%")
print(f"🏠 Hogares 2020: {cnpv['TOTHOG'].sum():,.0f}")
print(f"🏠 Hogares 2025 (ajustados): {tothog_2025:,.0f}")
print(f"📈 Crecimiento de hogares: {100*(tothog_2025/cnpv['TOTHOG'].sum() - 1):+.2f}%")
print(f"👴 Población 60+ 2025: {cnpv['P_60YMAS_2025'].sum():,.0f}")
print("="*70)
print("\n✅ B11 v2 completado. Listo para B12 v4 (raking sobre base 2025).")