import pandas as pd
import numpy as np
from pathlib import Path

PROYECTO_ROOT = Path(__file__).resolve().parent.parent
DIR_PROCESSED = PROYECTO_ROOT / 'data' / 'processed'

print("🔄 B12 v5: Raking IPF correcto (ajuste por celda) sobre base 2025...")

# ------------------------------------------
# 1. CARGAR
# ------------------------------------------
enut = pd.read_csv(DIR_PROCESSED / '10_Caract_Econ_Hogar_ENUT_Proc.csv', low_memory=False)
cnpv = pd.read_csv(DIR_PROCESSED / '14_CNPV_CDMX_AGEBS_2025.csv', low_memory=False)

# ------------------------------------------
# 2. BANDERAS CRUDAS + CHEqueo DE DISJUNCIÓN
# ------------------------------------------
fac_raw = pd.to_numeric(enut['FAC_HOG_NUM'], errors='coerce').fillna(1)
jf_raw  = pd.to_numeric(enut['HOG_JEF_F'], errors='coerce').fillna(0)
jm_raw  = pd.to_numeric(enut['HOG_JEF_M'], errors='coerce').fillna(0)

if jf_raw.max() > 1.5:
    enut['JEFA_F'] = (jf_raw / fac_raw).round().clip(0, 1).astype(int)
    enut['JEFA_M'] = (jm_raw / fac_raw).round().clip(0, 1).astype(int)
else:
    enut['JEFA_F'] = jf_raw.astype(int)
    enut['JEFA_M'] = jm_raw.astype(int)
enut['FAC_HOG_ORIG'] = fac_raw

# Diagnóstico de disjunción (crítico para que el IPF funcione)
ambos = ((enut['JEFA_F'] == 1) & (enut['JEFA_M'] == 1)).sum()
ninguno = ((enut['JEFA_F'] == 0) & (enut['JEFA_M'] == 0)).sum()
print(f"   🔎 Hogares con AMBAS banderas (debe ser 0): {ambos}")
print(f"   🔎 Hogares con NINGUNA bandera (sin jefe):  {ninguno}")
if ambos > 0:
    # Forzar exclusividad: si ambos=1, quedarse con el que tenga mayor flag crudo
    enut.loc[enut['JEFA_F'] == 1, 'JEFA_M'] = 0
    print("   ⚠️  Se forzó exclusividad F sobre M en los casos ambiguos.")

# ------------------------------------------
# 3. OBJETIVOS 2025 CON IDENTIDAD GARANTIZADA
# ------------------------------------------
obj_T = int(cnpv['TOTHOG_2025'].sum())
obj_F = int(cnpv['HOGJEF_F_2025'].sum())
obj_M = obj_T - obj_F   # ← DERIVADO, no proyectado (mata el False)
print(f"\n   🎯 Objetivos 2025: T={obj_T:,} | F={obj_F:,} | M(derivado)={obj_M:,}")
print(f"      Verificación F+M=T: {obj_F + obj_M == obj_T}")

# ------------------------------------------
# 4. RAKING IPF CORRECTO (ajuste por celda)
# ------------------------------------------
w = enut['FAC_HOG_ORIG'].values.astype(float).copy()
mask_F = (enut['JEFA_F'] == 1).values
mask_M = (enut['JEFA_M'] == 1).values
targets = [(mask_F, obj_F), (mask_M, obj_M)]

print("\n🔄 Iteraciones IPF:")
for it in range(1, 51):
    w_old = w.copy()
    for mask, tgt in targets:
        actual = w[mask].sum()
        if actual > 0:
            w[mask] *= tgt / actual      # ← SOLO las filas de la celda
    err = np.max(np.abs(w - w_old) / np.maximum(w_old, 1e-10))
    if err < 1e-10:
        print(f"   ✅ Convergió en {it} iteraciones (tol={err:.2e})")
        break

enut['FAC_HOG_CAL'] = w
enut['RAZON_CAL']   = enut['FAC_HOG_CAL'] / enut['FAC_HOG_ORIG']

# ------------------------------------------
# 5. VALIDACIÓN
# ------------------------------------------
print("\n🔍 Validación post-calibración:")
act_T = enut['FAC_HOG_CAL'].sum()
act_F = enut.loc[mask_F, 'FAC_HOG_CAL'].sum()
act_M = enut.loc[mask_M, 'FAC_HOG_CAL'].sum()
for name, a, o in [('Total', act_T, obj_T), ('Jefatura F', act_F, obj_F), ('Jefatura M', act_M, obj_M)]:
    e = 100 * (a - o) / o
    print(f"   {'✅' if abs(e) < 0.01 else '⚠️'} {name:<12}: {a:>12,.0f} vs {o:>12,.0f}  ({e:+.4f}%)")

# ------------------------------------------
# 6. DIAGNÓSTICO DE RAZÓN (ahora SÍ debe diferir F vs M)
# ------------------------------------------
r_F = enut.loc[mask_F, 'RAZON_CAL'].mean()
r_M = enut.loc[mask_M, 'RAZON_CAL'].mean()
print(f"\n   • Razón media Jefa F: {r_F:.4f}")
print(f"   • Razón media Jefe M: {r_M:.4f}")
print(f"   • Diferencia F vs M:  {r_F - r_M:+.4f}  ← debe ser ≠ 0")
print(f"   • Hogares sin jefe (no ajustados): {ninguno}")

# ------------------------------------------
# 7. GUARDAR
# ------------------------------------------
enut[['LLAVEVIV', 'LLAVEHOG', 'JEFA_F', 'JEFA_M', 'FAC_HOG_ORIG', 'FAC_HOG_CAL', 'RAZON_CAL']].to_csv(
    DIR_PROCESSED / '15_FAC_HOG_CALIBRADO_2025.csv', index=False, encoding='utf-8-sig')
print("\n✅ Guardado: 15_FAC_HOG_CALIBRADO_2025.csv")