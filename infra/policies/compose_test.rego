# Unit tests for compose.rego and compose_prod.rego:  conftest verify -p infra/policies
package compose_test

import rego.v1

import data.compose
import data.compose_prod

hardened := {
	"read_only": true,
	"security_opt": ["no-new-privileges:true"],
	"cap_drop": ["ALL"],
	"deploy": {"resources": {"limits": {"memory": "256M"}}},
	"logging": {"options": {"max-size": "10m"}},
}

good := {
	"services": {
		"db": object.union(hardened, {"image": "postgres:16.6-alpine", "user": "postgres", "env_file": ".env", "networks": ["data"]}),
		"backend": object.union(hardened, {"build": {"context": "./backend"}, "env_file": ".env", "networks": ["data"]}),
		"frontend": object.union(hardened, {"build": {"context": "./frontend"}, "env_file": ".env"}),
		"caddy": object.union(hardened, {"image": "caddy:2.10.2-alpine", "user": "1000:1000", "ports": ["8443:8443"]}),
	},
	"networks": {"data": {"internal": true}},
}

with_service(name, patch) := json.patch(good, [{"op": "add", "path": sprintf("/services/%s/%s", [name, k]), "value": v} | some k, v in patch])

has_rule(result, id) if {
	some msg in result
	startswith(msg, id)
}

test_good_stack_passes_all_rules if {
	count(compose.deny) == 0 with input as good
	count(compose_prod.deny) == 0 with input as good
}

test_privileged_denied if {
	has_rule(compose.deny, "CO-01") with input as with_service("backend", {"privileged": true})
}

test_docker_socket_denied if {
	has_rule(compose.deny, "CO-01") with input as with_service("backend", {"volumes": ["/var/run/docker.sock:/var/run/docker.sock"]})
}

test_published_db_denied if {
	has_rule(compose.deny, "CO-02") with input as with_service("db", {"ports": ["5432:5432"]})
}

test_backend_on_all_interfaces_denied if {
	has_rule(compose.deny, "CO-02") with input as with_service("backend", {"ports": ["8000:8000"]})
}

test_plaintext_password_denied if {
	has_rule(compose.deny, "CO-03") with input as with_service("db", {"environment": {"POSTGRES_PASSWORD": "hunter2"}})
}

test_password_in_url_denied if {
	has_rule(compose.deny, "CO-03") with input as with_service("backend", {"environment": {"DATABASE_URL": "postgresql://u:hunter2@db/x"}})
}

test_env_reference_allowed if {
	count(compose.deny) == 0 with input as with_service("backend", {"environment": {"DATABASE_URL": "postgresql://u:${POSTGRES_PASSWORD}@db/x", "API_KEY": "${API_KEY}"}})
}

test_latest_image_denied if {
	has_rule(compose.deny, "CO-04") with input as with_service("db", {"image": "postgres:latest"})
}

test_missing_no_new_privileges_denied if {
	has_rule(compose.deny, "CO-05") with input as with_service("backend", {"security_opt": []})
}

test_only_proxy_publishes_ports if {
	has_rule(compose_prod.deny, "PR-01") with input as with_service("frontend", {"ports": ["3000:3000"]})
}

test_db_on_non_internal_network_denied if {
	has_rule(compose_prod.deny, "PR-02") with input as json.patch(good, [{"op": "replace", "path": "/networks/data/internal", "value": false}])
}

test_writable_root_fs_denied if {
	has_rule(compose_prod.deny, "PR-03") with input as with_service("backend", {"read_only": false})
}

test_extra_capability_denied if {
	has_rule(compose_prod.deny, "PR-03") with input as with_service("caddy", {"cap_add": ["SYS_ADMIN"]})
}

test_third_party_root_user_denied if {
	has_rule(compose_prod.deny, "PR-03") with input as with_service("caddy", {"user": "root"})
}

test_missing_memory_limit_denied if {
	has_rule(compose_prod.deny, "PR-04") with input as with_service("backend", {"deploy": {}})
}

test_missing_log_rotation_denied if {
	has_rule(compose_prod.deny, "PR-05") with input as with_service("backend", {"logging": {}})
}
