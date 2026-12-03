# Publicar el visor en VS Code Marketplace

[Read in English](PUBLISHING.md).

Esto es **aparte** de subir el código a git. Publicar en el Marketplace hace que
cualquiera lo instale con un clic desde VS Code. Requiere una cuenta de editor (ya no
hace falta token: ver abajo). El `.vsix` generado con `npx @vscode/vsce package` sirve
siempre para instalar a mano.

## Publicar una versión (trusted publishing, sin token)

El workflow `.github/workflows/vsix.yml` se ejecuta al empujar un tag `viewer-vX.Y.Z`:

```bash
# la versión del tag debe coincidir con editor/package.json
git tag -a viewer-v0.9.24 -m "hipercampo viewer 0.9.24"
git push origin viewer-v0.9.24
```

El job `package` instala las dependencias bloqueadas, compila, ejecuta los contratos de
localización y los tests Playwright en Chromium, comprueba la versión del tag, empaqueta
el `.vsix` y **lo adjunta a la release de GitHub de ese tag**.

El job `publish` espera **tu aprobación** (el entorno `marketplace` te tiene como revisor
obligatorio) y publica ese mismo `.vsix` con `vsce publish --oidc`: **Trusted Publishing**
del Marketplace. GitHub demuestra al Marketplace que la petición viene de este repo, de
`vsix.yml` y del entorno `marketplace`, y recibe una credencial que caduca en 15 minutos.
**No se guarda ningún token**, ni en GitHub ni en ninguna parte; no hay `VSCE_PAT`.

Configuración de un solo uso (ya hecha para `armandojaleo/hipercampo`):

1. Marketplace → <https://marketplace.visualstudio.com/manage> → publisher
   `armandojaleo` → **Trusted Publishing → Create**: owner `armandojaleo`, repositorio
   `hipercampo`, workflow `vsix.yml`, entorno `marketplace`.
2. GitHub → *Settings → Environments → `marketplace`*: **Required reviewers** = el dueño.

Si la política no coincide (por ejemplo, si se renombra `vsix.yml`), `vsce` falla y no
publica nada; nunca recurre a un token. Los PAT globales ("All accessible organizations")
se retiraron el 2026-12-01, así que la vía antigua de `VSCE_PAT` ya no existe.

## Publicar a mano (sin workflow)

```bash
cd editor
npm ci
npx playwright install chromium
npm run test:all
npx @vscode/vsce package
# y sube el .vsix en la página del publisher (+ New extension / Update)
```

## Presentación antes de publicar

- El icono 128×128 y `galleryBanner` ya están integrados en `package.json`.
- Las capturas del README (inglés y español, oscuro y claro) se regeneran con
  `npm run screenshots` a partir de los datos inventados de `tools/showcase.js`; hazlo cada
  vez que cambie el aspecto del visor. Se enlazan por URL desde `main`, así que no van
  dentro del `.vsix`.
- Revisar `LICENSE` (MIT del repo) y `repository` en `package.json`.
