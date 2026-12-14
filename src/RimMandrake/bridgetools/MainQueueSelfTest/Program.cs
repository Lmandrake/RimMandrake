// Offline harness for JawaBenchMainQueue.cs (bridge review 2026-12-13, family-invokeasync-omits-cancellation-token).
// Run: python3 src/RimMandrake/bridgetools/selftest_main_queue.py. No game, no SDK DLL: the two SDK interfaces are
// stubbed below with the members the wrapper reads, and ServerQueue copies the queue of RimBridgeServer 2026-12-04
// (RimBridgeMainThread.cs:36-176 as decompiled in MEASURED_NO_GAME.md): the body is queued first, a token that can be
// cancelled registers CancelIfPending, and Pump runs every body still pending.
using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using JawaBench.BridgeTools;

namespace RimBridgeServer.Sdk
{
    public interface IRimBridgeMainThread
    {
        bool IsMainThread { get; }
        Task<T> InvokeAsync<T>(Func<T> func, CancellationToken cancellationToken = default(CancellationToken));
        Task InvokeAsync(Action action, CancellationToken cancellationToken = default(CancellationToken));
    }

    public interface IRimBridgeContext
    {
        IRimBridgeMainThread MainThread { get; }
    }
}

namespace MainQueueSelfTest
{
    using RimBridgeServer.Sdk;

    internal sealed class ServerQueue : IRimBridgeMainThread
    {
        private sealed class Item
        {
            internal int State;                 // 0 pending, 1 running, 2 done, 3 cancelled
            internal Action Run;
            internal Action Cancel;
        }

        private readonly Queue<Item> _pending = new Queue<Item>();
        internal readonly bool HonoursToken;
        internal ServerQueue(bool honoursToken) { HonoursToken = honoursToken; }
        public bool IsMainThread => false;
        internal int Count { get { lock (_pending) return _pending.Count; } }

        public Task<T> InvokeAsync<T>(Func<T> func, CancellationToken cancellationToken = default(CancellationToken))
        {
            var tcs = new TaskCompletionSource<T>(TaskCreationOptions.RunContinuationsAsynchronously);
            var item = new Item();
            item.Run = () =>
            {
                if (Interlocked.CompareExchange(ref item.State, 1, 0) != 0) return;
                try { tcs.TrySetResult(func()); } catch (Exception e) { tcs.TrySetException(e); }
                item.State = 2;
            };
            item.Cancel = () => { if (Interlocked.CompareExchange(ref item.State, 3, 0) == 0) tcs.TrySetCanceled(cancellationToken); };
            lock (_pending) _pending.Enqueue(item);
            if (HonoursToken && cancellationToken.CanBeCanceled) cancellationToken.Register(item.Cancel);
            return tcs.Task;
        }

        public Task InvokeAsync(Action action, CancellationToken cancellationToken = default(CancellationToken))
        {
            return InvokeAsync<int>(() => { action(); return 0; }, cancellationToken);
        }

        /// <summary>One frame: run every body still pending.</summary>
        internal void Pump()
        {
            while (true)
            {
                Item i;
                lock (_pending) { if (_pending.Count == 0) return; i = _pending.Dequeue(); }
                i.Run();
            }
        }
    }

    internal sealed class Ctx : IRimBridgeContext
    {
        internal readonly ServerQueue Q;
        internal Ctx(bool honoursToken) { Q = new ServerQueue(honoursToken); }
        public IRimBridgeMainThread MainThread => Q;
    }

    internal static class Program
    {
        private static void Need(bool ok, string why) { if (!ok) throw new Exception(why); }

        private static string Outcome(Task t)
        {
            try { t.Wait(TimeSpan.FromSeconds(5)); }
            catch (AggregateException e) { return e.InnerException is OperationCanceledException ? "cancelled" : "threw " + e.InnerException.GetType().Name; }
            return t.IsCompleted ? "ran" : "still waiting";
        }

        private static int Main()
        {
            int failed = 0;
            void Check(string name, Action test)
            {
                try { test(); Console.WriteLine("U " + name + " ok"); }
                catch (Exception e) { failed++; Console.WriteLine("U " + name + " " + e.Message.Replace('\n', ' ')); }
            }

            // Calibration: the instrument must see the harm. The old call shape (no token) runs a body whose client gave up.
            Check("old_shape_runs_after_giveup", () =>
            {
                var c = new Ctx(true); int runs = 0; var cts = new CancellationTokenSource();
                var t = c.MainThread.InvokeAsync(() => ++runs);
                cts.Cancel(); c.Q.Pump();
                Need(runs == 1, "the stand-in server queue did not run an untokened body after the client gave up; it cannot show the harm");
            });

            Check("body_whose_client_gave_up_does_not_run", () =>
            {
                var c = new Ctx(true); int runs = 0; var cts = new CancellationTokenSource();
                var t = c.OnMain(() => ++runs, cts.Token);
                cts.Cancel(); c.Q.Pump();
                Need(runs == 0, "the body ran " + runs + " time(s) after the client gave up");
                Need(Outcome(t) == "cancelled", "the tool saw " + Outcome(t) + ", want cancelled");
            });

            Check("retry_after_stall_runs_one_body", () =>
            {
                var c = new Ctx(true); int raids = 0;
                var first = new CancellationTokenSource();
                var a = c.OnMain(() => ++raids, first.Token);
                first.Cancel();                                   // the server's deadline: the client is told timed_out
                var b = c.OnMain(() => ++raids, new CancellationTokenSource().Token);   // the client retries
                c.Q.Pump();                                       // frames resume
                Need(raids == 1, raids + " bodies ran, want 1");
                Need(Outcome(a) == "cancelled" && Outcome(b) == "ran", "first " + Outcome(a) + ", retry " + Outcome(b));
            });

            Check("token_blind_queue_still_drops_the_body", () =>
            {
                var c = new Ctx(false); int runs = 0; var cts = new CancellationTokenSource();
                var t = c.OnMain(() => ++runs, cts.Token);
                cts.Cancel(); c.Q.Pump();
                Need(runs == 0, "the body ran on a queue that ignores the token");
                Need(Outcome(t) == "cancelled", "the tool saw " + Outcome(t) + ", want cancelled");
            });

            Check("already_cancelled_is_not_queued", () =>
            {
                var c = new Ctx(true); var cts = new CancellationTokenSource(); cts.Cancel();
                var t = c.OnMain(() => 1, cts.Token);
                Need(c.Q.Count == 0, "a body was queued for a client that had already gone");
                Need(Outcome(t) == "cancelled", "the tool saw " + Outcome(t));
            });

            Check("live_call_returns_the_body_value", () =>
            {
                var c = new Ctx(true); var cts = new CancellationTokenSource();
                var t = c.OnMain<object>(() => "read-back", cts.Token);
                c.Q.Pump();
                Need(Outcome(t) == "ran" && (string)t.Result == "read-back", "got " + Outcome(t));
            });

            Check("body_exception_reaches_the_tool", () =>
            {
                var c = new Ctx(true);
                var t = c.OnMain<int>(() => throw new InvalidOperationException("x"), CancellationToken.None);
                c.Q.Pump();
                Need(Outcome(t) == "threw InvalidOperationException", "got " + Outcome(t));
            });

            Check("action_body_whose_client_gave_up_does_not_run", () =>
            {
                var c = new Ctx(false); int runs = 0; var cts = new CancellationTokenSource();
                Task t = c.OnMain(() => { runs++; }, cts.Token);
                cts.Cancel(); c.Q.Pump();
                Need(runs == 0 && Outcome(t) == "cancelled", "runs " + runs + ", " + Outcome(t));
                var honouring = new Ctx(true);
                using var pending = new CancellationTokenSource();
                Task queued = honouring.OnMain(() => { runs++; }, pending.Token);
                pending.Cancel();
                Need(Outcome(queued) == "cancelled", "the queued action did not cancel before the next frame");
                honouring.Q.Pump();
                Need(runs == 0, "the cancelled action ran when frames resumed");
                var live = c.OnMain(() => { runs++; }, CancellationToken.None);
                c.Q.Pump();
                Need(runs == 1 && Outcome(live) == "ran", "a live action body: runs " + runs + ", " + Outcome(live));
            });

            Check("cleanup_runs_after_the_client_gave_up", () =>
            {
                var c = new Ctx(true); int restored = 0; var cts = new CancellationTokenSource(); cts.Cancel();
                var t = c.OnMainEvenIfCancelled(() => ++restored);
                c.Q.Pump();
                Need(restored == 1 && Outcome(t) == "ran", "the restore ran " + restored + " time(s), " + Outcome(t));
            });

            return failed == 0 ? 0 : 1;
        }
    }
}
