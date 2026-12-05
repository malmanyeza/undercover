import { ClaimPage, InstructionsPage, QueuePage } from "./pages";
import { useHashRoute } from "./router";

function page(hash: string) {
  const claim = /^#\/claims\/([\w-]+)$/.exec(hash);
  if (claim) return <ClaimPage key={claim[1]} claimId={claim[1]} />;
  if (hash === "#/instructions") return <InstructionsPage />;
  return <QueuePage />;
}

export function App() {
  const hash = useHashRoute();
  return (
    <>
      <header className="topbar">
        <a className="brand" href="#/">
          UnderCover
        </a>
        <nav className="topnav">
          <a href="#/">Queue</a>
          <a href="#/instructions">Instructions</a>
        </nav>
      </header>
      {page(hash)}
    </>
  );
}
