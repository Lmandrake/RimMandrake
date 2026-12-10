// NOT-COMPILED: this source template is deliberately excluded from the raw project.
// selftest_scene_force.py inserts the production StartGiven body and stages the generated copy via CoreDir.
using System;
using System.Collections.Generic;
using System.Linq;

namespace JawaBench.BridgeTools
{
    internal sealed class WorkOrderFixture
    {
        private sealed class WorkGiverDef { }
        private static class DefDatabase<T> where T : new()
        {
            private static readonly T Def = new T();
            public static T GetNamedSilentFail(string _) { return Def; }
        }

        private sealed class Job
        {
            public int loadID;
            public WorkGiverDef workGiverDef;
        }

        private sealed class QueuedJob
        {
            public Job job;
        }

        private sealed class JobTracker
        {
            public Job curJob = new Job();
            public List<QueuedJob> jobQueue = new List<QueuedJob>();

            public void StartJob(Job job, JobCondition condition, object sourceNode,
                bool resume, bool cancelStances, object tree, object tag)
            {
                throw new InvalidOperationException("This fixture only runs the float-menu path.");
            }
        }

        private sealed class Thinker { public object MainThinkTree => null; }
        private sealed class Pawn
        {
            public JobTracker jobs = new JobTracker();
            public Thinker thinker = new Thinker();
        }

        private sealed class FloatMenuOption { public Action action; }
        private enum JobCondition { InterruptForced }
        private sealed class ThinkResult
        {
            public Job Job => null;
            public object SourceNode => null;
            public object Tag => null;
        }

        private readonly Pawn pawn = new Pawn();
        private Pawn P(string actor) { return pawn; }
        private static string JobText(Job job) { return job?.loadID.ToString(); }

        // INSERT_START_GIVEN

        public static string Check()
        {
            var host = new WorkOrderFixture();
            var giver = DefDatabase<WorkGiverDef>.GetNamedSilentFail("HaulGeneral");
            var queue = host.pawn.jobs.jobQueue;
            queue.Add(new QueuedJob { job = new Job { loadID = 1, workGiverDef = giver } });
            var option = new FloatMenuOption { action = () => { } };
            var answer = new GiverAnswer { Via = "WorkGiverDef:HaulGeneral", Job = option };
            var order = new OrderReq { Actor = "hauler", Target = "itemB" };

            // Failed reservation while queueing leaves the existing queue as it was.
            if (host.StartGiven(order, answer).Queued)
                return "FAIL a failed reservation reported the older job as queued";

            option.action = () => queue.Add(new QueuedJob { job = new Job { loadID = 3, workGiverDef = new WorkGiverDef() } });
            if (host.StartGiven(order, answer).Queued)
                return "FAIL a job from another work giver was reported as queued";

            option.action = () => queue.Add(new QueuedJob { job = new Job { loadID = 2, workGiverDef = giver } });
            return host.StartGiven(order, answer).Queued ? "ok" : "FAIL the new work job was not reported as queued";
        }
    }
}
