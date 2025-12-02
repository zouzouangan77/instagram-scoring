# Corrections Nécessaires

## 🔧 Corrections à Appliquer

### 1. ChangeDetection: Remplacer `0` par `ChangeDetectionStrategy.OnPush`

Dans **TOUS** les composants, remplacer:
```typescript
changeDetection: 0,
```

Par:
```typescript
import { ChangeDetectionStrategy } from '@angular/core';
// ...
changeDetection: ChangeDetectionStrategy.OnPush,
```

**Fichiers concernés:**
- `src/app/features/dashboard/dashboard.component.ts`
- `src/app/features/scoring/individual-scoring.component.ts`
- `src/app/features/scoring/batch-scoring.component.ts`
- `src/app/features/synthesis/synthesis.component.ts`
- `src/app/features/monitoring/monitoring.component.ts`
- `src/app/features/admin/admin.component.ts`
- `src/app/shared/layout/header.component.ts`
- `src/app/shared/layout/sidebar.component.ts`

### 2. Propriété `http` privée dans ScoringService

Dans `src/app/services/scoring.service.ts` ligne 104, changer:
```typescript
return this.http.get(`${this.baseUrl}/scoring/task/${taskId}/download`, {
```

Par:
```typescript
return this.get<Blob>(`/scoring/task/${taskId}/download`, {
```

Ou bien dans `api-base.service.ts`, changer `private http` en `protected http`.

### 3. TailwindCSS v4 - @reference dans styles inline

TailwindCSS v4 nécessite `@reference` pour les styles dans les composants.

**Option A: Passer à Tailwind v3 (Recommandé pour simplicité)**

```bash
npm uninstall tailwindcss @tailwindcss/postcss
npm install -D tailwindcss@^3 postcss autoprefixer
npx tailwindcss init
```

Modifier `src/styles.css`:
```css
@tailwind base;
@tailwind components;
@tailwind utilities;
```

**Option B: Utiliser @reference dans chaque composant (Tailwind v4)**

En haut du bloc `styles` de chaque composant, ajouter:
```typescript
  styles: `
    @reference;

    .dashboard { @apply space-y-8; }
    // ... rest of styles
  `,
```

## ✅ Correction Rapide Recommandée

### Downgrade à Tailwind v3 (Plus Simple)

```bash
# 1. Désinstaller Tailwind v4
npm uninstall tailwindcss @tailwindcss/postcss @tailwindcss/node

# 2. Installer Tailwind v3
npm install -D tailwindcss@^3 postcss@^8 autoprefixer@^10

# 3. Créer tailwind.config.js
npx tailwindcss init

# 4. Modifier src/styles.css
# Remplacer @import "tailwindcss" par:
@tailwind base;
@tailwind components;
@tailwind utilities;

# 5. Builder
npm run build
```

### Fix des ChangeDetection

Créer un script de remplacement:
```bash
find src/app -name "*.ts" -exec sed -i 's/changeDetection: 0,/changeDetection: ChangeDetectionStrategy.OnPush,/g' {} \;
```

Et ajouter l'import manuellement dans chaque fichier modifié:
```typescript
import { Component, ..., ChangeDetectionStrategy } from '@angular/core';
```

## 📝 Après les Corrections

Une fois toutes les corrections appliquées:

```bash
# Builder
npm run build

# Lancer le dev server
npm start

# Ouvrir http://localhost:4200
```

## 🎯 Résumé des Problèmes

1. **ChangeDetection** - Raccourci `0` pas valide (utilisé par erreur pour concision)
2. **Propriété http** - Accès privé, nécessite protected ou utiliser get()
3. **Tailwind v4** - Syntaxe différente de v3, nécessite @reference

## 🚀 Application Fonctionnelle

Une fois ces correctifs appliqués, l'application sera pleinement fonctionnelle avec:
- ✅ Dashboard analytique
- ✅ Scoring individuel avec progression
- ✅ Scoring batch (manuel + DB)
- ✅ Synthèse avec export Excel
- ✅ Monitoring en temps réel
- ✅ Administration système
- ✅ Interface responsive et professionnelle

## 💡 Alternative Rapide

Si vous voulez tester rapidement sans corriger TailwindCSS, vous pouvez temporairement supprimer tous les styles inline des composants et utiliser du CSS basique.

Ou utiliser ma recommandation: **downgrade vers Tailwind v3** qui est plus stable avec Angular.
