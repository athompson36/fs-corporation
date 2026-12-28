import argparse
from datetime import timedelta
import json
from pathlib import Path
from .core import Company, now


def demo(c):
    if c.status()["completions"]:
        return c.status()
    policy={"version":c.policy()["version"]+1,"company_budget_cents":5000,"grants":{}}
    for actor,actions in (("engineering-head",["draft","prepare_pr"]),("contractor",["provision_room"])):
        policy["grants"][actor]={"actions":actions,"projects":["demo-app"],"budget_cents":2000,
          "per_action_cents":500,"expires_at":(now()+timedelta(days=30)).isoformat(),
          "requires_approval":["prepare_pr"] if actor=="engineering-head" else []}
    pid=c.propose_policy("engineering-head",policy,"Demo: delegate app drafting and approved facilities work")
    c.approve_policy("human-ceo",pid)
    output=c.execute_mock(actor="engineering-head",project="demo-app",action="draft",cost=150,task_id="demo-deliverable")
    c.inspect_quality("quality:Quality Inspector",output["id"],output["artifact_hash"],"pass")
    c.accept_project("human-ceo",output["id"],output["artifact_hash"])
    c.approve_expansion("human-ceo","expansion-demo-app")
    c.build_mock("contractor","expansion-demo-app")
    c.ingest_signal(source="https://example.com/demo-platform-announcement",title="Synthetic platform update",
      published_at=now().isoformat(),observed_at=now().isoformat(),summary="Demo fixture only; no real market claim.")
    return c.status()


def main():
    p=argparse.ArgumentParser(description="FS-Corporation offline reference core; no network or model spend")
    p.add_argument("command",choices=["demo","status","audit","backup","restore","import-worker","export-worker","worker-template"])
    p.add_argument("--db",default=".local/company.db")
    p.add_argument("--dest",default=".local/company.backup.db")
    p.add_argument("--markdown",help="Path to a custom worker .md blueprint file (for import-worker)")
    p.add_argument("--sprite",help="Optional path to a PNG/WebP/JPEG sprite image (for import-worker)")
    p.add_argument("--employee",help="Employee ID (for export-worker)")
    p.add_argument("--out",help="Optional output file path (for export-worker or worker-template)")
    p.add_argument("--actor",default="human-ceo",help="Actor ID performing import-worker (default: human-ceo)")
    args=p.parse_args()
    if args.command=="worker-template":
        from .custom_worker import CANONICAL_TEMPLATE_MARKDOWN
        if args.out:
            Path(args.out).write_text(CANONICAL_TEMPLATE_MARKDOWN,encoding="utf-8")
            print(json.dumps({"written":args.out},indent=2))
        else:
            print(CANONICAL_TEMPLATE_MARKDOWN,end="")
        return
    Path(args.db).parent.mkdir(parents=True,exist_ok=True)
    c=Company(args.db)
    try:
        if args.command=="demo": result=demo(c)
        elif args.command=="audit": result={"audit_valid":c.verify_audit()}
        elif args.command=="backup": result={"backup":c.backup(args.dest)}
        elif args.command=="restore": result=c.restore(args.dest)
        elif args.command=="import-worker":
            if not args.markdown:
                p.error("--markdown is required for import-worker")
            from .custom_worker import create_custom_worker
            md_path=Path(args.markdown)
            md_text=md_path.read_text(encoding="utf-8")
            sp_bytes=None
            sp_name=None
            if args.sprite:
                sp_path=Path(args.sprite)
                sp_bytes=sp_path.read_bytes()
                sp_name=sp_path.name
            result=create_custom_worker(
                c,args.actor,md_text,sprite_image_bytes=sp_bytes,sprite_filename=sp_name
            )
        elif args.command=="export-worker":
            if not args.employee:
                p.error("--employee is required for export-worker")
            from .custom_worker import export_worker_markdown
            md_out=export_worker_markdown(c,args.employee)
            if args.out:
                Path(args.out).write_text(md_out,encoding="utf-8")
                result={"employee_id":args.employee,"written":args.out}
            else:
                print(md_out,end="")
                return
        else: result=c.status()
        print(json.dumps(result,indent=2))
    finally: c.close()

if __name__=="__main__": main()
