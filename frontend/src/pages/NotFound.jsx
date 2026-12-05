import { Link } from "react-router";
import { PageHeader } from "../components/ui.jsx";

export default function NotFound() {
  return (
    <div className="page page-narrow">
      <PageHeader title="Page not found" />
      <p className="lead">
        There is nothing at this address. <Link to="/" className="text-link">Go to Today</Link>
      </p>
    </div>
  );
}
