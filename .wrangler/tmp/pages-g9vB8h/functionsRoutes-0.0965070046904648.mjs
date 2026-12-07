import { onRequestGet as __assets_carte__nom__js_onRequestGet } from "/workspaces/portolea/functions/assets/carte/[nom].js"
import { onRequestPost as __api_contact_js_onRequestPost } from "/workspaces/portolea/functions/api/contact.js"
import { onRequestPost as __api_entreprise_verification_js_onRequestPost } from "/workspaces/portolea/functions/api/entreprise-verification.js"
import { onRequestPost as __api_flotte_analyse_js_onRequestPost } from "/workspaces/portolea/functions/api/flotte-analyse.js"
import { onRequestPost as __api_recherche_vide_js_onRequestPost } from "/workspaces/portolea/functions/api/recherche-vide.js"
import { onRequestGet as __index_js_onRequestGet } from "/workspaces/portolea/functions/index.js"

export const routes = [
    {
      routePath: "/assets/carte/:nom",
      mountPath: "/assets/carte",
      method: "GET",
      middlewares: [],
      modules: [__assets_carte__nom__js_onRequestGet],
    },
  {
      routePath: "/api/contact",
      mountPath: "/api",
      method: "POST",
      middlewares: [],
      modules: [__api_contact_js_onRequestPost],
    },
  {
      routePath: "/api/entreprise-verification",
      mountPath: "/api",
      method: "POST",
      middlewares: [],
      modules: [__api_entreprise_verification_js_onRequestPost],
    },
  {
      routePath: "/api/flotte-analyse",
      mountPath: "/api",
      method: "POST",
      middlewares: [],
      modules: [__api_flotte_analyse_js_onRequestPost],
    },
  {
      routePath: "/api/recherche-vide",
      mountPath: "/api",
      method: "POST",
      middlewares: [],
      modules: [__api_recherche_vide_js_onRequestPost],
    },
  {
      routePath: "/",
      mountPath: "/",
      method: "GET",
      middlewares: [],
      modules: [__index_js_onRequestGet],
    },
  ]