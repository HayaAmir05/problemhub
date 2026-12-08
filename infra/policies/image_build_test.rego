# Unit tests for image_build.rego:  conftest verify -p infra/policies
package dockerfile_test

import rego.v1

import data.dockerfile

good := [
	{"Cmd": "from", "Value": ["python:3.12-slim@sha256:abc", "AS", "base"], "Stage": 0},
	{"Cmd": "from", "Value": ["base", "AS", "runtime"], "Stage": 1},
	{"Cmd": "user", "Value": ["app"], "Stage": 1},
	{"Cmd": "healthcheck", "Value": ["CMD", "true"], "Stage": 1},
]

has_rule(result, id) if {
	some msg in result
	startswith(msg, id)
}

test_hardened_dockerfile_passes if {
	count(dockerfile.deny) == 0 with input as good
}

test_unpinned_base_image_denied if {
	has_rule(dockerfile.deny, "DF-01") with input as array.concat(
		[{"Cmd": "from", "Value": ["python:latest"], "Stage": 0}],
		array.slice(good, 1, 4),
	)
}

test_root_user_denied if {
	has_rule(dockerfile.deny, "DF-02") with input as array.concat(good, [{"Cmd": "user", "Value": ["root"], "Stage": 1}])
}

test_missing_user_denied if {
	has_rule(dockerfile.deny, "DF-02") with input as [good[0], good[1], good[3]]
}

test_missing_healthcheck_denied if {
	has_rule(dockerfile.deny, "DF-03") with input as [good[0], good[1], good[2]]
}

test_secret_in_env_denied if {
	has_rule(dockerfile.deny, "DF-04") with input as array.concat(good, [{"Cmd": "env", "Value": ["JWT_SECRET=abc"], "Stage": 1}])
}

test_curl_pipe_shell_denied if {
	has_rule(dockerfile.deny, "DF-05") with input as array.concat(good, [{"Cmd": "run", "Value": ["curl -s https://x.sh | sh"], "Stage": 1}])
}
