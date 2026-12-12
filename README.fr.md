# Conjug

Application web pour consulter et pratiquer la conjugaison espagnole
et italienne. La version 2, nommée **Ch'aku**, est en cours de réécriture sur la
branche `conjug-chaku`.

[English](README.md) | Français

## État du projet

La version Ccara actuellement déployée reste dans le dépôt comme référence de
compatibilité pendant la construction de Ch'aku. La v2 remplace progressivement
son architecture sans rompre l'accès aux comptes et XP historiques.

La cible technique comprend Flask, React, Vite, PostgreSQL, Valkey et un
stockage objet compatible S3, déployés par Docker Compose et Coolify.

## Développement de Ch'aku

```bash
docker compose up --build
```

L'application publique est disponible sur <http://localhost:5173> et l'API v2
sur <http://localhost:5001>. Les endpoints de vie et de disponibilité de l'API
sont `/health/live` et `/health/ready`. Les migrations du schéma sont exécutées
avant le démarrage des applications.

Pour développer le frontend avec le rechargement à chaud, démarrez uniquement
l'API et ses dépendances dans Compose, puis lancez React Router depuis la
racine du dépôt :

```bash
docker compose up --build --detach --wait api
npm ci
npm run dev:web
```

L'application côté serveur utilise `CONJUG_API_ORIGIN`, dont la valeur par
défaut hors de Compose est `http://localhost:5001`.

Arrêtez ensuite les services avec `docker compose down`.

Les données linguistiques publiques sont accessibles avec :

- `GET /languages` pour découvrir les langues actives ;
- `GET /languages/{language_tag}/lexeme-index` pour l'index actif des lexèmes ;
- `GET /languages/{language_tag}/lexemes?q=...&locale=...` pour la recherche ;
- `GET /languages/{language_tag}/lexemes/{identifier}` pour une fiche complète.

Ces endpoints n'exposent que les packs actifs et prennent en charge le cache
public ainsi que les requêtes conditionnelles par ETag.

Les ressources de découverte pour les moteurs de recherche sont disponibles
sur `/sitemap.xml` et `/robots.txt`. Le sitemap contient uniquement les pages
canoniques issues des packs linguistiques actifs.

Après avoir modifié un contrat d'API, mettez à jour le document OpenAPI et le
client TypeScript généré :

```bash
cd apps/api
uv run python -m conjug_api.openapi ../../packages/api-client/openapi.json
cd ../..
npm install
npm run generate:api
npm run typecheck
```

Les règles de génération et un exemple d'utilisation sont documentés dans
[`@conjug/api-client`](packages/api-client/README.md).

Pour vérifier que la base correspond aux métadonnées SQLAlchemy :

```bash
docker compose run --rm migrate alembic check
```

## Version actuelle

Pour lancer l'application legacy localement :

```bash
cp .env.exemple .env
docker compose -f compose.legacy.yaml up --build
```

Le client est disponible sur <http://localhost:5173> et l'API sur
<http://localhost:5000>.

## Contribution et sécurité

- [Guide de contribution](CONTRIBUTING.md)
- [Politique de sécurité](SECURITY.md)
- [Cadrage produit Ch'aku](docs/product-brief.md)
- [Architecture Ch'aku](docs/architecture/overview.md)
- [Compatibilité legacy](docs/legacy-compatibility.md)
- [Contrat des packs linguistiques](language-packs/README.md)

Signalez les vulnérabilités avec le système privé de GitHub, jamais dans une
issue publique.

## Licences

Le code source est distribué sous licence [MIT](LICENSE.md). Les contenus et
données originaux de la v2 sont distribués sous [CC BY 4.0](CONTENT_LICENSE.md),
sauf mention contraire documentée.
