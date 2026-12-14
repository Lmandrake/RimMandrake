using System;
using System.Threading;
using System.Threading.Tasks;
using RimBridgeServer.Sdk;

namespace JawaBench.BridgeTools
{
    /// <summary>
    /// The one door from a companion tool to RimWorld's main thread (bridge review 2026-12-13,
    /// family-invokeasync-omits-cancellation-token; evidence: MEASURED_NO_GAME.md in
    /// infrastructure/agents/outside_review/bridge_code_review_2026-12-13/).
    ///
    /// Danger: the server queues a main-thread body and returns `timed_out` to the client when its deadline
    /// cancels the tool's token, but a body queued WITHOUT that token cannot be taken off the queue. With frames
    /// stopped (a long event, a load), a client's retry queues a second body, and both run when frames resume
    /// (two raids from one intended call).
    ///
    /// Promise of <see cref="OnMain{T}"/>: a body whose caller gave up before the body started does not run, and
    /// the awaiting tool sees an OperationCanceledException. The token is required, so a site cannot forget it.
    /// The wrapper checks the token itself when the body is dequeued, so the promise does not rest on the queue
    /// honouring the token. A body that has already started finishes.
    ///
    /// <see cref="OnMainEvenIfCancelled{T}"/> is the named route for a cleanup or restore that must land after
    /// the caller gave up (a finally that puts back game speed, removes a timer, ends a suite).
    ///
    /// Test: src/RimMandrake/bridgetools/selftest_main_queue.py (MainQueueSelfTest/Program.cs) and its source
    /// check that no other file calls MainThread.InvokeAsync.
    /// </summary>
    internal static class JawaBenchMainQueue
    {
        internal static async Task<T> OnMain<T>(this IRimBridgeContext ctx, Func<T> body, CancellationToken cancellationToken)
        {
            cancellationToken.ThrowIfCancellationRequested();
            bool ran = false;
            T result = await ctx.MainThread.InvokeAsync(() =>
            {
                if (cancellationToken.IsCancellationRequested) return default(T);   // no throw on the main thread: the caller throws below
                ran = true;
                return body();
            }, cancellationToken).ConfigureAwait(false);
            if (!ran) throw new OperationCanceledException(cancellationToken);
            return result;
        }

        internal static async Task OnMain(this IRimBridgeContext ctx, Action body, CancellationToken cancellationToken)
        {
            cancellationToken.ThrowIfCancellationRequested();
            bool ran = false;
            await ctx.MainThread.InvokeAsync(() =>
            {
                if (cancellationToken.IsCancellationRequested) return;
                ran = true;
                body();
            }, cancellationToken).ConfigureAwait(false);
            if (!ran) throw new OperationCanceledException(cancellationToken);
        }

        /// <summary>A cleanup that must run although the caller gave up: no token, on purpose.</summary>
        internal static Task<T> OnMainEvenIfCancelled<T>(this IRimBridgeContext ctx, Func<T> body)
        {
            return ctx.MainThread.InvokeAsync(body);
        }

        /// <summary>A cleanup that must run although the caller gave up: no token, on purpose.</summary>
        internal static Task OnMainEvenIfCancelled(this IRimBridgeContext ctx, Action body)
        {
            return ctx.MainThread.InvokeAsync(body);
        }
    }
}
