import { ClaimPage, QueuePage } from "./pages";
import { useHashRoute } from "./router";

export function App() {
  const hash = useHashRoute();
  const claim = /^#\/claims\/([\w-]+)$/.exec(hash);
  return (
    <>
      <header className="topbar">
        <a className="brand" href="#/">
          UnderCover
        </a>
      </header>
      {claim ? <ClaimPage key={claim[1]} claimId={claim[1]} /> : <QueuePage />}
    </>
  );
}
