# AWS evidence

Proof that the KitKeeper stack was deployed to AWS (region `ap-southeast-1`, stack `kitkeeper`) and works end to end.
Captured on 26 November 2026 (files 01 to 12) and 10 December 2026 (files 13 and 14). The AWS account number is masked as `<account-id>` in every file and screenshot.

The Track C checks from the brief map to the files like this:

| Brief item | Evidence |
|---|---|
| API route | `shot-02`, `shot-03`, `shot-04`, `04-curl-tests.txt`, `08-api-gateway.txt` |
| Function test | `04-curl-tests.txt`, `05-lambda-config.txt`, `10-cloudwatch-log-stream.txt` |
| Failure and recovery | `shot-11`, `shot-12`, `shot-13`, `shot-14` |
| Data persistence | `shot-07`, `13-persistence-test.txt`, `11-sample-loan-created.txt`, `12-dynamodb-items.txt` |
| Security tests | `shot-08`, `shot-09`, `shot-10`, `14-security-tests.txt`, `shot-05`, `06-iam-role-policy.txt` |
| Storage permissions | `shot-05`, `06-iam-role-policy.txt`, `07-dynamodb-table.txt`, `shot-06`, `12-dynamodb-items.txt` |

## Screenshots (real terminal captures)

| File | What it shows |
|---|---|
| `shot-01-identity-stack.png` | `aws sts get-caller-identity` as the IAM user `kitkeeper-deployer` (not root), and the CloudFormation stack in `CREATE_COMPLETE` |
| `shot-02-post-create.png` | `POST /loans` returns `HTTP/2 201` with a JSON response |
| `shot-03-get-200.png` | `GET /loans/{loanId}` returns `HTTP/2 200` with the stored loan |
| `shot-04-get-404.png` | `GET` of an unknown id returns `HTTP/2 404` and `{"error": "loan not found"}` |
| `shot-05-iam-policy.png` | The function's inline IAM policy: exactly four DynamoDB actions on the single `KitKeeperLoans` table ARN, no wildcards |
| `shot-06-dynamodb-count.png` | `aws dynamodb scan --query Count` shows the written items are in the table |
| `shot-07-dynamodb-item.png` | AWS Console, DynamoDB, `KitKeeperLoans`, Explore items: the sample loan created on 2026-11-26 is still stored on 10 December (persistence). Account name and id are masked |
| `shot-08-iam-policy-json.png` | AWS Console, IAM: the function's inline policy JSON, four DynamoDB actions on the single table ARN, no wildcards. Account id masked |
| `shot-09-iam-role-summary.png` | AWS Console, IAM: the function's execution role with its two policies (basic logging and the inline DynamoDB policy). Account id masked |
| `shot-10-security-tests.png` | Terminal: malformed JSON gives `400`, a request from an unlisted origin gets no CORS header, and `GET /loans` (no such route) gives `404` |
| `shot-11-lambda-env-normal.png` | Failure test, before: AWS Console, Lambda, Environment variables, `TABLE_NAME` is `KitKeeperLoans`. Account id masked |
| `shot-12-api-500.png` | Failure test, during: `TABLE_NAME` was set to a wrong table name on the live function. `GET /loans/{id}` returns `500` and `{"error": "internal server error"}`, with no internal detail in the response |
| `shot-13-cloudwatch-error.png` | Failure test, cause: CloudWatch Logs show the full traceback ending in `AccessDeniedException ... dynamodb:GetItem on resource: ...table/KitKeeperLoansWRONG`. The role may only touch the one table, so IAM refused the wrong one. Account id masked |
| `shot-14-recovered-200.png` | Recovery: `TABLE_NAME` restored to `KitKeeperLoans`, the same request returns `200` and the same loan. No data was lost because the table was never touched |

## Command output (saved text)

| File | What it shows |
|---|---|
| `01-sts-get-caller-identity.txt` | Identity used to deploy |
| `02-sam-deploy.txt` | Full `sam deploy` output, every resource created, stack outputs |
| `03-cloudformation-stack.txt` | Stack status, tags, outputs and the list of created resources |
| `04-curl-tests.txt` | `tests/smoke_test.sh` run: 21 of 21 steps passed. Create, get, extend, return, delete, derived overdue flag, 9 negative cases, plus a throttle check |
| `05-lambda-config.txt` | Function runtime (Python 3.12), 128 MB, 10 s timeout, `TABLE_NAME` environment variable, tags |
| `06-iam-role-policy.txt` | Execution role: the basic logging policy plus the least-privilege inline policy |
| `07-dynamodb-table.txt` | Table `KitKeeperLoans`, partition key `loanId`, on-demand billing, encryption at rest |
| `08-api-gateway.txt` | The four routes and the throttling settings (10 requests per second, burst 20) |
| `09-cloudwatch-log-group.txt` | Log group with 7-day retention |
| `10-cloudwatch-log-stream.txt` | Real invocation logs (request bodies are never logged) |
| `11-sample-loan-created.txt` | The sample loan written for the DynamoDB checks |
| `12-dynamodb-items.txt` | Items stored in the table |
| `13-persistence-test.txt` | The loan written on 26 November is read back on 10 December, through the API and straight from DynamoDB, after the stack was updated |
| `14-security-tests.txt` | Malformed and hostile requests, unknown routes, CORS allowed and blocked origins, and an IAM policy simulation showing the role can do only the four DynamoDB actions on the one table |

## Notes

- The throttle check in `04-curl-tests.txt` also shows some `503` responses. The AWS account has a Lambda concurrency limit of 10,
  so a burst of 20 parallel requests exceeds it. This is an account limit, not an application error. API Gateway throttling (`429`) works as configured.
- The first request after idle took about 6.5 s (cold start, see `10-cloudwatch-log-stream.txt`). Later requests took 10 to 50 ms.
- The API has no authentication yet (a planned extension), so the stack is deleted when idle.
