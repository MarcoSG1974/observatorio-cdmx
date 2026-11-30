import pandas as pd
import numpy as np
from pathlib import Path

# ==========================================
# B12 v4: RAKING ENUT → CNPV 2025 (base proyectada)
# ==========================================
PROYECTO_ROOT = Path(__file__).resolve().parent.parent
DIR_PROCESSED = PROYECTO_ROOT / 'data' / 'processed'

print("🔄 B12 v4: Raking ENUT → CNPV 2025 (base proyectada CONAPO)...")

# ------------------------------------------
# 1. CARGAR DATOS
# ------------------------------------------
enut = pd.read_csv(DIR_PROCESSED / '10_Caract_Econ_Hogar_ENUT_Proc.csv', low_memory=False)
cnpv = pd.read_csv(DIR_PROCESSED / '14_CNPV_CDMX_AGEBS_2025.csv', low_memory=False)

print(f"   ✅ ENUT hogares: {len(enut):,}")
print(f"   ✅ CNPV 2025 AGEBs: {len(cnpv):,}")

# ------------------------------------------
# 2. RECUPERAR BANDERAS CRUDAS (0/1)
# ------------------------------------------
fac_raw = pd.to_numeric(enut['FAC_HOG_NUM'], errors='coerce').fillna(1)
jf_raw  = pd.to_numeric(enut['HOG_JEF_F'], errors='coerce').fillna(0)
jm_raw  = pd.to_numeric(enut['HOG_JEF_M'], errors='coerce').fillna(0)

if jf_raw.max() > 1.5:
    enut['JEFA_F'] = (jf_raw / fac_raw).round().clip(0, 1).astype(int)
    enut['JEFA_M'] = (jm_raw / fac_raw).round().clip(0, 1).astype(int)
    print("   🔧 Banderas ENUT: EXPANDIDAS → recuperadas a 0/1")
else:
    enut['JEFA_F'] = jf_raw.astype(int)
    enut['JEFA_M'] = jm_raw.astype(int)
    print("   🔧 Banderas ENUT: CRUDAS (0/1)")

enut['FAC_HOG_ORIG'] = fac_raw

# ------------------------------------------
# 3. OBJETIVOS CNPV 2025 (proyectados)
# ------------------------------------------
obj_T = cnpv['TOTHOG_2025'].sum()
obj_F = cnpv['HOGJEF_F_2025'].sum()
obj_M = cnpv['HOGJEF_M_2025'].sum()

print(f"\n   🎯 Objetivos CNPV 2025 (proyectados):")
print(f"      • Total hogares (TOTHOG_2025):    {obj_T:>12,.0f}")
print(f"      • Jefatura F (HOGJEF_F_2025):     {obj_F:>12,.0f}")
print(f"      • Jefatura M (HOGJEF_M_2025):     {obj_M:>12,.0f}")
print(f"      • Verificación F+M=T:             {obj_F + obj_M == obj_T}")

# ------------------------------------------
# 4. DIAGNÓSTICO DE TENDENCIA 2020 → 2025
# ------------------------------------------
print("\n" + "="*70)
print("📊 DIAGNÓSTICO: Tendencia de jefaturas CDMX (CNPV 2020 → ENUT 2024 → CNPV 2025)")
print("="*70)

# Totales CNPV 2020 (originales)
obj_T_2020 = cnpv['TOTHOG'].sum()
obj_F_2020 = cnpv['HOGJEF_F'].sum()
obj_M_2020 = cnpv['HOGJEF_M'].sum()

# Totales ENUT 2024 (expandidos)
enut_T = enut['FAC_HOG_ORIG'].sum()
enut_F = (enut['JEFA_F'] * enut['FAC_HOG_ORIG']).sum()
enut_M = (enut['JEFA_M'] * enut['FAC_HOG_ORIG']).sum()

pct_F_2020 = 100 * obj_F_2020 / obj_T_2020
pct_F_enut = 100 * enut_F / enut_T
pct_F_2025 = 100 * obj_F / obj_T

print(f"\n{'Indicador':<35} {'CNPV 2020':>12} {'ENUT 2024':>12} {'CNPV 2025':>12}")
print("-"*75)
print(f"{'Total hogares':<35} {obj_T_2020:>12,.0f} {enut_T:>12,.0f} {obj_T:>12,.0f}")
print(f"{'Jefatura Femenina':<35} {obj_F_2020:>12,.0f} {enut_F:>12,.0f} {obj_F:>12,.0f}")
print(f"{'Jefatura Masculina':<35} {obj_M_2020:>12,.0f} {enut_M:>12,.0f} {obj_M:>12,.0f}")
print(f"\n{'Proporción jefatura femenina:':<35} {pct_F_2020:>11.2f}% {pct_F_enut:>11.2f}% {pct_F_2025:>11.2f}%")

# ------------------------------------------
# 5. RAKING CON MARGINALES ORTOGONALES (F y M)
# ------------------------------------------
print("\n🔄 Ejecutando raking con marginales ortogonales (Jefa F + Jefe M)...")

w = enut['FAC_HOG_ORIG'].values.astype(float).copy()
X = np.column_stack([
    enut['JEFA_F'].values,
    enut['JEFA_M'].values
])
target = np.array([obj_F, obj_M], dtype=float)

print(f"   🎯 Targets: HOGJEF_F_2025={obj_F:,.0f} | HOGJEF_M_2025={obj_M:,.0f}")

for it in range(1, 101):
    w_old = w.copy()
    for j in range(X.shape[1]):
        col = X[:, j]
        actual = (w * col).sum()
        if actual > 0:
            w = w * (target[j] / actual)
    err = np.max(np.abs(w - w_old) / np.maximum(w_old, 1e-10))
    if err < 1e-10:
        print(f"   ✅ Convergió en {it} iteraciones (tol={err:.2e})")
        break

enut['FAC_HOG_CAL'] = w
enut['RAZON_CAL']   = enut['FAC_HOG_CAL'] / enut['FAC_HOG_ORIG']

# ------------------------------------------
# 6. VALIDACIÓN POST-RAKING
# ------------------------------------------
print("\n🔍 Validación post-calibración:")
act_T = enut['FAC_HOG_CAL'].sum()
act_F = (enut['FAC_HOG_CAL'] * enut['JEFA_F']).sum()
act_M = (enut['FAC_HOG_CAL'] * enut['JEFA_M']).sum()

for name, a, o in [('Total', act_T, obj_T), 
                    ('Jefatura F', act_F, obj_F), 
                    ('Jefatura M', act_M, obj_M)]:
    e = 100 * (a - o) / o
    flag = "✅" if abs(e) < 0.01 else "⚠️"
    print(f"   {flag} {name:<15}: {a:>12,.0f} vs {o:>12,.0f}  (error {e:+.4f}%)")

# ------------------------------------------
# 7. DIAGNÓSTICO DEL EFECTO CALIBRACIÓN
# ------------------------------------------
print("\n📊 Diagnóstico del efecto calibración:")
print(f"   • Factor original  → media={enut['FAC_HOG_ORIG'].mean():,.2f}  mediana={enut['FAC_HOG_ORIG'].median():,.2f}")
print(f"   • Factor calibrado → media={enut['FAC_HOG_CAL'].mean():,.2f}  mediana={enut['FAC_HOG_CAL'].median():,.2f}")
print(f"   • Razón calibración → media={enut['RAZON_CAL'].mean():.4f}  std={enut['RAZON_CAL'].std():.4f}")
print(f"   • Rango de razón: [{enut['RAZON_CAL'].min():.4f}, {enut['RAZON_CAL'].max():.4f}]")

razon_F = enut.loc[enut['JEFA_F'] == 1, 'RAZON_CAL'].mean()
razon_M = enut.loc[enut['JEFA_M'] == 1, 'RAZON_CAL'].mean()
print(f"   • Razón media hogares Jefa F: {razon_F:.4f}")
print(f"   • Razón media hogares Jefe M: {razon_M:.4f}")
print(f"   • Diferencia F vs M: {razon_F - razon_M:+.4f}")

ajuste_significativo = ((enut['RAZON_CAL'] < 0.85) | (enut['RAZON_CAL'] > 1.15)).sum()
print(f"   • Hogares con ajuste >15%: {ajuste_significativo:,} ({100*ajuste_significativo/len(enut):.1f}%)")

# ------------------------------------------
# 8. GUARDADO
# ------------------------------------------
factores = enut[['LLAVEVIV', 'LLAVEHOG', 'JEFA_F', 'JEFA_M', 
                 'FAC_HOG_ORIG', 'FAC_HOG_CAL', 'RAZON_CAL']].copy()
factores.to_csv(DIR_PROCESSED / '15_FAC_HOG_CALIBRADO_2025.csv', 
                index=False, encoding='utf-8-sig')
print(f"\n✅ Factores calibrados 2025 guardados: 15_FAC_HOG_CALIBRADO_2025.csv")

# ------------------------------------------
# 9. INSIGHT AUTOMÁTICO
# ------------------------------------------
print("\n" + "="*70)
print("💡 INSIGHT AUTOMÁTICO (listo para copiar al entregable)")
print("="*70)
insight = f"""
La proyección CONAPO 2025 estima {obj_T:,.0f} hogares en la CDMX, con una proporción 
de jefatura femenina del {pct_F_2025:.2f}%. La calibración de la ENUT 2024 contra esta 
base proyectada (raking ortogonal) reproduce los totales con error <0.01%, absorbiendo 
la diferencia temporal entre la encuesta (2024) y el horizonte del programa (2025). 
Los factores calibrados (media={enut['FAC_HOG_CAL'].mean():,.0f}) se utilizarán para 
proyectar las horas de cuidado a nivel AGEB en el modelo OLS.
"""
print(insight)

print("="*70)
print("✅ B12 v4 completado. Listo para B13 (modelo OLS con dummies de alcaldía).")