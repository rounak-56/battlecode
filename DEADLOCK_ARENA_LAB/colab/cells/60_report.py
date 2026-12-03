report = os.path.join(RUN, "summary.md")
print(open(report, encoding="utf-8").read()[:6000] if os.path.exists(report) else "no report at " + report)
