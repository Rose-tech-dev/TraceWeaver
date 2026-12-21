from __future__ import annotations
import argparse
from pathlib import Path
from urllib.parse import parse_qs
from .localweb import Response, serve
from .workspace import Workspace


def application(workspace):
    def dispatch(method, url, body):
        query = parse_qs(url.query)
        identifier = query.get("dataset", [None])[0]
        if method == "GET" and url.path == "/api/workspace":
            return workspace.report(identifier)
        if method == "GET" and url.path == "/api/export":
            return Response(
                workspace.report(identifier),
                headers={
                    "Content-Disposition": 'attachment; filename="traceweaver-investigation.json"'
                },
            )
        if method == "POST" and url.path == "/api/import":
            created = workspace.import_logs(
                name=body["name"],
                content=body["content"],
                format=body.get("format", "canonical"),
                service=body.get("service", "customer-vault"),
                preserve_order=body.get("preserve_order", False),
            )
            return workspace.report(created["id"])
        if method == "POST" and url.path == "/api/config":
            return workspace.configure(body["dataset"], body["config"])
        if method == "POST" and url.path == "/api/disposition":
            return workspace.classify(
                body["dataset"],
                body["alert_id"],
                body["status"],
                body.get("note", ""),
                body["expected_version"],
            )
        return Response({"error": "route not found"}, 404)

    return dispatch


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8412)
    parser.add_argument("--data", default=".workspace")
    args = parser.parse_args()
    serve(
        application(Workspace(Path(args.data))),
        Path(__file__).resolve().parents[1] / "web-dist",
        args.port,
        "TraceWeaver",
    )
