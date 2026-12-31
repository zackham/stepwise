# Wait for a Git review across a Stepwise restart

A test runner on another machine has a patch ready. Someone still needs
to review it. This flow saves the run ID so you can restart Stepwise while
the reviewer is away.

Use a local [Hexagon control plane and a paired runner](https://github.com/NexusFox88/Hexagon/blob/cd55670c9b6e4aa2bf4ba8f0f9514100a8ff27e7/docs/connected-runner.md)
with a delivery-enabled Git task. Install the Python wheel from
[SDK v0.2.0](https://github.com/NexusFox88/Hexagon/releases/tag/sdk-v0.2.0)
in the environment used by `python3`. The engine has no SDK dependency.

Run this from the Stepwise checkout in a fresh project. Use your own runner ID, workspace
and task name. Keep the request ID if you need to retry a dispatch.

```sh
export PATH="$PWD/examples/hexagon:$PATH"
export HEXAGON_RUNNER_ID="<paired runner ID>"
export HEXAGON_WORKSPACE=delivery-shop
export HEXAGON_TASK=verify
stepwise init --no-skill
stepwise server start --host 127.0.0.1 --no-open
request_id=$(python3 -c 'import uuid; print(uuid.uuid4())')
stepwise run examples/hexagon/FLOW.yaml --async --input request_id="$request_id"
```

Save the returned job ID. Check progress with
`stepwise status <job_id> --output json`. Start the server with the
same environment after a restart. A local one-shot run exits as soon
as the poll suspends, so use the server for this example.

Review the patch in Hexagon. If the checks fail, request a repair and
review the new revision. After the checks pass, choose what to do with
the result. The flow returns the run ID and final state. A rejection
fails the flow. A connection error during polling leaves it waiting.

The [extension](../../docs/how-to-plugins.md) never approves a change.
Its commands read Stepwise's input file. The task and workspace come
from the operator's environment. Use a fresh request ID for a new patch
and a separate Stepwise workspace for each concurrent job.

Stopping Stepwise leaves the remote task running. Cancel it in Hexagon
if you want to stop it. To recover an interrupted dispatch, use the same
request ID, runner and task. A repeated request retrieves the existing
review even if the first response never reached Stepwise.
