# D host V2: owned worker-start hook, START HOLD

`offline_demo_host_v2.offline_demo_host_v2()` is OFF; explicit enable is
HOLD before importing `app`, selecting a profile, or allocating a socket.
This does not arm a policy or accept receipt-shaped caller input.

The actual old `LocalServer.process_request` uses `ThreadingMixIn` for
normal requests and a directly spawned reserved STOP thread. It loses both
thread handles, and legacy `start_pair_console` also loses its handle. The
new `_WorkerHooks` routes both fixed existing request thread signatures and
the console/watcher signatures through NZ842's `start_registered` before
start. Exact slot transfer, saturation, refusal, uncertain start, and
closure fence are exercised with real threads/STOP ledger and inert requests.
A pre-registration refusal returns the slot; uncertain registration/start
is HOLD without retry or inferred cleanup. No ordinary fallback.

Current construction explicitly requires the synthetic shutdown owner and an
unconstructed server (no socket or server address). It captures the exact
bound worker methods and semaphores; rechecks shape and owner at entry and
just before registration. Drift poisons the owner and refuses replay. This
is a cooperating in-process contract, not an arbitrary Python sandbox. The
actual historical `app.LocalServer` cannot be used: NZ842 requires the
exact class and a pre-construction creation marker it does not install.
Moreover non-R1 app import imports engine and external_providers, and the
actual receipt issuer is still absent. Do not patch `app.LocalServer`, fake
OFFLINE_DEMO, or assign a marker to an existing listener.

Next implementation: independently reviewed versioned D app/constructor
that consumes the real native-owner one-use receipt *before* importing
product or creating any socket; its exact class and creation marker must
be recognized by a scoped revised shutdown-owner contract. Construct with
`bind_and_activate=False`, install owner before exclusive loopback bind,
then recover only after successful bind. Wire the fixed hooks to all
worker starts; close saturated/refused requests without rerouting. A
separate exact supervisor must own serve loop, deadline and STOP flight,
revoke pairing, seal, close original listener without blocking joins, and
observe positive original thread/socket cessation. The old close_server's
persistence result is not cleanup evidence. No live start, native proof,
provider, export, or operational authority is established here.
