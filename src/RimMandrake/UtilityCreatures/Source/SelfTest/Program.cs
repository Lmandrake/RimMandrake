using System;
using System.Collections.Generic;

namespace RimMandrake.UtilityCreatures.SelfTest
{
	internal static class Program
	{
		internal static int Failures;
		internal static int Checks;

		internal static void Assert(bool cond, string message)
		{
			Checks++;
			if (!cond)
			{
				Failures++;
				Console.Error.WriteLine("FAIL: " + message);
			}
		}

		private static int Main(string[] args)
		{
			string only = "all";
			for (int i = 0; i < args.Length; i++)
			{
				if (args[i] == "--only" && i + 1 < args.Length)
				{
					only = args[i + 1].Trim().ToLowerInvariant();
				}
			}

			var suites = new Dictionary<string, Action>
			{
				{ "order", OrderKernelChecks.Run },
				{ "gizmo", GizmoRuleChecks.Run },
				{ "nature", NatureKernelChecks.Run },
				{ "settings", SettingsKernelChecks.Run },
				{ "urge", NatureUrgeChecks.Run },
			};

			if (only == "all")
			{
				foreach (KeyValuePair<string, Action> kv in suites)
				{
					kv.Value();
				}
			}
			else if (suites.TryGetValue(only, out Action fn))
			{
				fn();
			}
			else
			{
				Console.Error.WriteLine("Unknown --only suite: " + only);
				return 2;
			}

			Console.WriteLine("SUMMARY suite=" + only + " checks=" + Checks + " failures=" + Failures);
			return Failures == 0 ? 0 : 1;
		}
	}
}
