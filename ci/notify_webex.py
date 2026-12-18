"""Post the result of a Jenkins build to the team's Webex space.

Called by the Jenkinsfile's `post` section:
    python ci/notify_webex.py SUCCESS     (or FAILURE / UNSTABLE)

Reads the JUnit reports in test-reports/ to count the tests, and these
variables (Jenkins sets the first five; the Webex ones come from a Jenkins
"Secret text" credential, never from the repository):
    JOB_NAME, BUILD_NUMBER, BUILD_URL, GIT_COMMIT, GIT_BRANCH,
    WEBEX_TOKEN, WEBEX_ROOM_ID

If Webex is not set up, it prints a note and exits 0 so the build itself is
never marked as failed because of a notification.
"""

import glob
import os
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from peekaboard import webex  # noqa: E402  (needs the path above)

ICONS = {"SUCCESS": "PASSED", "FAILURE": "FAILED", "UNSTABLE": "UNSTABLE"}


def count_tests(folder="test-reports"):
    """Return (tests, failures) from every JUnit XML file in `folder`."""
    tests = failures = 0
    for path in glob.glob(os.path.join(folder, "*.xml")):
        root = ET.parse(path).getroot()
        suites = [root] if root.tag == "testsuite" else root.iter("testsuite")
        for suite in suites:
            tests += int(suite.get("tests", 0))
            failures += int(suite.get("failures", 0)) + int(suite.get("errors", 0))
    return tests, failures


def build_message(status, env, tests, failures):
    """Markdown for the Webex space."""
    word = ICONS.get(status, status)
    commit = (env.get("GIT_COMMIT") or "unknown")[:7]
    branch = (env.get("GIT_BRANCH") or "unknown").replace("origin/", "")
    lines = [f"**Jenkins build {word}: {env.get('JOB_NAME', 'Peek-a-Board')} "
             f"#{env.get('BUILD_NUMBER', '?')}**",
             f"- Branch `{branch}`, commit `{commit}`",
             f"- Unit tests: {tests - failures}/{tests} passed"]
    if status == "SUCCESS":
        lines.append("- Lint, tests, coverage and the demo stand-up all passed - safe to merge.")
    else:
        lines.append("- Do not merge until this is fixed.")
    if env.get("BUILD_URL"):
        lines.append(f"- Details: {env['BUILD_URL']}")
    return "\n".join(lines)


def main(argv=None, env=None):
    argv = sys.argv[1:] if argv is None else argv
    env = os.environ if env is None else env
    status = (argv[0] if argv else "UNKNOWN").upper()
    tests, failures = count_tests()
    message = build_message(status, env, tests, failures)
    print(message)
    config = webex.settings(env)
    if config is None:
        print("Webex not set up (WEBEX_TOKEN / WEBEX_ROOM_ID) - notification skipped.")
        return 0
    try:
        webex.send(*config, message)
    except webex.WebexFailed as err:
        print(f"Webex notification failed: {err}")
        return 0
    print("Build result posted to Webex.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
