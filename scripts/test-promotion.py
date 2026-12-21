"""Approval binds a maintainer reaction to a single, unchanged candidate."""
from promotion import BOT, MAINTAINER, approval, next_tag

issue = dict(user=dict(id=BOT), state="open", title="candidate")
comment = dict(user=dict(id=BOT), body="digest", created_at="original", updated_at="original")
vote = dict(user=dict(id=MAINTAINER), content="+1", created_at="2026-03-30T22:30:00Z")
day = approval(issue, [comment], [vote], "candidate", "digest")
assert day == "v2026.03.31"
assert next_tag(day, {"v2026.03.30"}) == day
assert next_tag(day, {day, day + ".1"}) == day + ".2"
for request, messages, reactions in [
	(dict(issue, state="closed"), [comment], [vote]),
	(dict(issue, user=dict(id=1)), [comment], [vote]),
	(issue, [dict(comment, updated_at="edited")], [vote]),
	(issue, [dict(comment, body="different")], [vote]),
	(issue, [dict(comment, user=dict(id=1))], [vote]),
	(issue, [comment, comment], [vote]),
	(issue, [comment], []),
	(issue, [comment], [dict(vote, user=dict(id=1))]),
	(issue, [comment], [dict(vote, content="-1")]),
]:
	try:
		approval(request, messages, reactions, "candidate", "digest")
	except ValueError:
		continue
	raise AssertionError("Invalid approval accepted")
print("Approval checks passed")
