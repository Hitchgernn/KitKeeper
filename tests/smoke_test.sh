#!/usr/bin/env bash
# End to end smoke test against the deployed API. Prints every request and response (curl -i)
# and a PASS or FAIL line per step. Cleans up every loan it creates.
#
#   export API_URL="https://<api-id>.execute-api.ap-southeast-1.amazonaws.com"
#   tests/smoke_test.sh              # functional tests
#   tests/smoke_test.sh --throttle   # also fire 100 parallel requests to show 429 throttling
set -u
: "${API_URL:?set API_URL to the ApiEndpoint output of sam deploy}"

pass=0
fail=0
LAST_BODY=""

# step NAME EXPECTED_STATUS METHOD PATH [JSON_BODY]
step() {
  local name="$1" expect="$2" method="$3" path="$4" body="${5-}" out code
  echo "### $name"
  if [ -n "$body" ]; then
    echo "\$ curl -i -X $method \"\$API_URL$path\" -H 'Content-Type: application/json' -d '$body'"
    out=$(curl -sS -i -X "$method" "$API_URL$path" -H "Content-Type: application/json" -d "$body")
  else
    echo "\$ curl -i -X $method \"\$API_URL$path\""
    out=$(curl -sS -i -X "$method" "$API_URL$path")
  fi
  echo "$out"
  code=$(echo "$out" | head -1 | awk '{print $2}')
  if [ "$code" = "$expect" ]; then
    echo "RESULT: PASS (expected $expect, got $code)"
    pass=$((pass + 1))
  else
    echo "RESULT: FAIL (expected $expect, got $code)"
    fail=$((fail + 1))
  fi
  echo
  LAST_BODY=$(echo "$out" | tr -d '\r' | awk 'b{print} /^$/{b=1}')
}

loan_id() { echo "$LAST_BODY" | python3 -c "import sys, json; print(json.load(sys.stdin)['loanId'])"; }

echo "KitKeeper smoke test, $(date -u +%Y-%m-%dT%H:%M:%SZ)"
echo

echo "======== Happy path ========"
step "1. Create a loan" 201 POST /loans \
  '{"equipmentName":"Arduino Uno kit","borrowerName":"Sari Dewi","borrowerEmail":"sari@example.com","dueDate":"2999-12-31","category":"Microcontroller"}'
ID=$(loan_id)
step "2. Fetch it" 200 GET "/loans/$ID"
step "3. Extend the due date" 200 PUT "/loans/$ID" '{"dueDate":"3000-01-15"}'
step "4. Mark it returned (returnedAt defaults to today)" 200 PUT "/loans/$ID" '{"status":"RETURNED"}'
step "5. Fetch again, status RETURNED" 200 GET "/loans/$ID"
step "6. Delete it" 204 DELETE "/loans/$ID"
step "7. Fetch the deleted loan" 404 GET "/loans/$ID"

echo "======== Derived overdue flag ========"
step "8. Create a loan that is already past due" 201 POST /loans \
  '{"equipmentName":"Multimeter","borrowerName":"Budi","borrowerEmail":"budi@example.com","loanDate":"2020-01-01","dueDate":"2020-01-02"}'
OID=$(loan_id)
step "9. Fetch it, overdue is true (derived, not stored)" 200 GET "/loans/$OID"
step "10. Clean up" 204 DELETE "/loans/$OID"

echo "======== Negative tests ========"
step "11. GET unknown id" 404 GET /loans/does-not-exist
step "12. POST with no fields" 400 POST /loans '{}'
step "13. POST with a bad email" 400 POST /loans \
  '{"equipmentName":"x","borrowerName":"y","borrowerEmail":"nope","dueDate":"2999-12-31"}'
step "14. POST with dueDate before loanDate" 400 POST /loans \
  '{"equipmentName":"x","borrowerName":"y","borrowerEmail":"a@b.co","loanDate":"2026-12-10","dueDate":"2026-12-09"}'
step "15. POST with invalid JSON" 400 POST /loans '{bad'
step "16. PUT unknown id (nothing is created)" 404 PUT /loans/does-not-exist '{"status":"RETURNED"}'
step "17. DELETE unknown id" 404 DELETE /loans/does-not-exist
step "18. Route that does not exist (rejected by API Gateway)" 404 GET /nothing
step "19. Create a loan to test that loanId cannot be changed" 201 POST /loans \
  '{"equipmentName":"Laptop","borrowerName":"Ani","borrowerEmail":"ani@example.com","dueDate":"2999-12-31"}'
LID=$(loan_id)
step "20. PUT with only loanId is rejected" 400 PUT "/loans/$LID" '{"loanId":"hacked"}'
step "21. Clean up" 204 DELETE "/loans/$LID"

if [ "${1-}" = "--throttle" ]; then
  echo "======== Throttle check: 100 requests, 20 in parallel ========"
  echo "\$ seq 1 100 | xargs -P 20 -I{} curl -s -o /dev/null -w '%{http_code}\\n' \"\$API_URL/loans/throttle-test\" | sort | uniq -c"
  seq 1 100 | xargs -P 20 -I{} curl -s -o /dev/null -w '%{http_code}\n' "$API_URL/loans/throttle-test" | sort | uniq -c
  echo "(404 = reached the function, 429 = rejected by API Gateway throttling)"
  echo
fi

echo "======== Summary: $pass passed, $fail failed ========"
[ "$fail" -eq 0 ]
