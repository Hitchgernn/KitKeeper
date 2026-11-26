# Manual API tests with curl

Run these against the deployed stack and save the output as evidence. Replace the URL with the
`ApiEndpoint` output of `sam deploy`.

```bash
export API_URL="https://<api-id>.execute-api.ap-southeast-1.amazonaws.com"
```

Expected status codes are the target behaviour. Until a route is implemented it answers `501`.

## Happy path

### 1. Create a loan (expect 201)
```bash
curl -i -X POST "$API_URL/loans" \
  -H "Content-Type: application/json" \
  -d '{"equipmentName":"Arduino Uno kit","borrowerName":"Sari Dewi","borrowerEmail":"sari@example.com","dueDate":"2026-12-16","category":"Microcontroller"}'
```

Keep the returned id for the next steps:
```bash
LOAN_ID=$(curl -s -X POST "$API_URL/loans" -H "Content-Type: application/json" \
  -d '{"equipmentName":"Multimeter","borrowerName":"Budi","borrowerEmail":"budi@example.com","dueDate":"2026-12-16"}' \
  | python3 -c "import sys, json; print(json.load(sys.stdin)['loanId'])")
echo "$LOAN_ID"
```

### 2. Fetch it (expect 200)
```bash
curl -i "$API_URL/loans/$LOAN_ID"
```

### 3. Extend the due date (expect 200)
```bash
curl -i -X PUT "$API_URL/loans/$LOAN_ID" -H "Content-Type: application/json" \
  -d '{"dueDate":"2026-12-30"}'
```

### 4. Mark it returned (expect 200, status RETURNED, returnedAt set to today)
```bash
curl -i -X PUT "$API_URL/loans/$LOAN_ID" -H "Content-Type: application/json" \
  -d '{"status":"RETURNED"}'
```

### 5. Delete it (expect 204, no body)
```bash
curl -i -X DELETE "$API_URL/loans/$LOAN_ID"
```

## Negative tests

| Test | Command | Expect |
|---|---|---|
| Unknown id | `curl -i "$API_URL/loans/does-not-exist"` | 404 `{"error": ...}` |
| Missing fields | `curl -i -X POST "$API_URL/loans" -H "Content-Type: application/json" -d '{}'` | 400 listing every missing field |
| Bad email | `curl -i -X POST "$API_URL/loans" -H "Content-Type: application/json" -d '{"equipmentName":"x","borrowerName":"y","borrowerEmail":"nope","dueDate":"2026-12-16"}'` | 400 |
| Due before loan date | `curl -i -X POST "$API_URL/loans" -H "Content-Type: application/json" -d '{"equipmentName":"x","borrowerName":"y","borrowerEmail":"a@b.co","loanDate":"2026-12-10","dueDate":"2026-12-09"}'` | 400 |
| Invalid JSON | `curl -i -X POST "$API_URL/loans" -H "Content-Type: application/json" -d '{bad'` | 400 |
| Update unknown id | `curl -i -X PUT "$API_URL/loans/does-not-exist" -H "Content-Type: application/json" -d '{"status":"RETURNED"}'` | 404, nothing created |
| Delete unknown id | `curl -i -X DELETE "$API_URL/loans/does-not-exist"` | 404 |
| Cannot change loanId | `curl -i -X PUT "$API_URL/loans/$LOAN_ID" -H "Content-Type: application/json" -d '{"loanId":"x"}'` | 400, nothing to update |

Note: a route that does not exist at all (for example `GET /nothing`) is rejected by API Gateway itself with
`{"message":"Not Found"}`, not by the function.

## Throttle check (optional)
The API allows 10 requests per second with a burst of 20. A quick loop of 100 requests should return some `429`:
```bash
for i in $(seq 1 100); do curl -s -o /dev/null -w "%{http_code}\n" "$API_URL/loans/test"; done | sort | uniq -c
```
