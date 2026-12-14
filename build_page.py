"""Inject data/dashboard.json into the HTML template -> dashboard.html"""
data = open("data/dashboard.json", encoding="utf-8").read()
html = open("dashboard.template.html", encoding="utf-8").read().replace("/*DATA*/", data)
open("dashboard.html", "w", encoding="utf-8").write(html)
print(len(html) // 1024, "KB")
