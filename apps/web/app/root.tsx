import {
  isRouteErrorResponse,
  Links,
  Meta,
  Outlet,
  Scripts,
  ScrollRestoration,
} from "react-router";

import type { Route } from "./+types/root";
import "./styles/global.css";

export function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="fr">
      <head>
        <meta charSet="utf-8" />
        <meta name="viewport" content="width=device-width, initial-scale=1" />
        <Meta />
        <Links />
      </head>
      <body>
        <a className="skip-link" href="#main-content">
          Aller au contenu
        </a>
        {children}
        <ScrollRestoration />
        <Scripts />
      </body>
    </html>
  );
}

export default function App() {
  return (
    <div className="page">
      <header>
        <a href="/" aria-label="Conjug, accueil">
          Conjug
        </a>
      </header>
      <main id="main-content">
        <Outlet />
      </main>
    </div>
  );
}

export function ErrorBoundary({ error }: Route.ErrorBoundaryProps) {
  let title = "Une erreur est survenue";
  let message = "La page ne peut pas être affichée pour le moment.";
  let stack: string | undefined;

  if (isRouteErrorResponse(error)) {
    if (error.status === 404) {
      title = "Page introuvable";
      message = "Cette page n’existe pas ou a été déplacée.";
    } else if (error.status === 503) {
      title = "Service temporairement indisponible";
      message = "Réessayez dans quelques instants.";
    }
  } else if (import.meta.env.DEV && error instanceof Error) {
    message = error.message;
    stack = error.stack;
  }

  return (
    <main className="page error-page" id="main-content">
      <h1>{title}</h1>
      <p>{message}</p>
      <p>
        <a href="/">Revenir à l’accueil</a>
      </p>
      {stack ? <pre>{stack}</pre> : null}
    </main>
  );
}
