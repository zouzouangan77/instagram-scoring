# Instagram Scoring Frontend

Interface web professionnelle pour l'API Instagram Scoring, construite avec Angular 21 et TailwindCSS.

## 🚀 Fonctionnalités

### ✅ Implémentées

- **Dashboard Analytique** - Vue d'ensemble avec statistiques en temps réel
- **Scoring Individuel** - Calcul de score pour un utilisateur avec suivi de progression
- **Scoring Batch** - Calcul de scores multiples (manuel ou depuis DB)
- **Synthèse d'Évangélisation** - Génération et export Excel
- **Monitoring** - Dashboard de métriques et performances
- **Administration** - Gestion du cache et configuration système
- **Navigation Responsive** - Sidebar avec navigation intuitive
- **Health Check** - Surveillance en temps réel de l'état système

## 🏗️ Architecture

```
src/app/
├── models/              # Types TypeScript (générés depuis OpenAPI)
├── services/            # Services API
│   ├── api-base.service.ts
│   ├── scoring.service.ts
│   ├── scorers.service.ts
│   ├── monitoring.service.ts
│   ├── admin.service.ts
│   └── data.service.ts
├── shared/              # Composants partagés
│   └── layout/
│       ├── sidebar.component.ts
│       └── header.component.ts
└── features/            # Modules fonctionnels
    ├── dashboard/
    ├── scoring/
    │   ├── individual-scoring.component.ts
    │   └── batch-scoring.component.ts
    ├── synthesis/
    ├── monitoring/
    └── admin/
```

## 🛠️ Technologies

- **Angular 21** - Framework frontend avec Signals
- **TypeScript 5.9** - Typage fort
- **TailwindCSS 4** - Styling utility-first
- **RxJS 7** - Programmation réactive
- **Chart.js + ng2-charts** - Visualisations de données
- **Standalone Components** - Architecture moderne Angular

## 📦 Installation

```bash
# Installer les dépendances
npm install

# Configurer l'URL de l'API
# Éditer src/app/services/api-base.service.ts
# Modifier: protected baseUrl = 'http://localhost:8000/api/instagram_scoring';
```

## 🚀 Démarrage

```bash
# Développement
npm start
# Ouvre http://localhost:4200

# Build production
npm run build

# Tests
npm test
```

## 🎨 Design System

### Palette de Couleurs

- **Primaire**: Bleu (blue-600) et Cyan (cyan-600)
- **Succès**: Vert (green-600)
- **Avertissement**: Jaune/Orange (yellow-600, orange-600)
- **Erreur**: Rouge (red-600)
- **Neutre**: Slate (slate-50 à slate-900)

### Composants UI

#### Cards
```html
<div class="bg-white rounded-xl p-6 shadow-md">
  <!-- Content -->
</div>
```

#### Buttons
```html
<button class="bg-blue-600 text-white px-6 py-3 rounded-lg hover:bg-blue-700">
  Action
</button>
```

#### Inputs
```html
<input class="w-full px-4 py-3 border border-slate-300 rounded-lg focus:ring-2 focus:ring-blue-500">
```

## 📡 API Endpoints

Consultez `IMPLEMENTATION_GUIDE.md` pour la liste complète des endpoints et exemples d'utilisation.

## 🔧 Configuration

### URL API

Modifiez `src/app/services/api-base.service.ts`:

```typescript
protected baseUrl = 'https://votre-api.com/api/instagram_scoring';
```

## 🐛 Débogage

### Problèmes Courants

**L'API ne répond pas**
```bash
# Vérifier que l'API backend tourne
curl http://localhost:8000/api/instagram_scoring/monitoring/health
```

**Erreur de compilation**
```bash
# Nettoyer et réinstaller
rm -rf node_modules package-lock.json
npm install
```

## 📚 Documentation Complète

Voir `IMPLEMENTATION_GUIDE.md` pour:
- Guide d'implémentation détaillé
- Exemples de code pour chaque composant
- Instructions d'extension
- Patterns et bonnes pratiques

## 📄 Licence

Propriétaire - Tous droits réservés

---

**Développé avec Angular 21 + TailwindCSS**
