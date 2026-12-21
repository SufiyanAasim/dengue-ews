import { Link } from "react-router-dom";

export function NotFoundPage() {
  return (
    <section className="glass max-w-xl p-8">
      <p className="eyebrow text-telemetry">404</p>
      <h1 className="page-title mt-1 text-2xl">Page not found</h1>
      <p className="page-sub mt-2">The address does not match any page of the dashboard.</p>
      <Link to="/" className="btn btn-primary mt-4">
        Back to overview
      </Link>
    </section>
  );
}
