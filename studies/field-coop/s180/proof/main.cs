// s179 offline proof driver (the s168proof pattern, rebuilt): the three selftests over the LIVE clone's files, compiled against
// verbatim-extracted members + hand stubs. NEVER constructs NetSyncSocket(true, ...) / the host role; never listens.
//   proof.exe            the three proof lines
//   proof.exe rows       + every failing row of each proof (reflection over the private Rows), first-chance exceptions traced
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Reflection;
using Memoria.Data;
using Memoria.Netsync;

namespace S179Proof
{
    static class Program
    {
        // the bench state the live game would hold: one FF9StateGlobal with a seeded party (the seat bracket's Probe borrows ff9.player's
        // first entry and the party member array, and puts both back after every pass)
        static void SeedBench()
        {
            FF9StateGlobal g = new FF9StateGlobal();
            g.player = new Dictionary<CharacterId, PLAYER>();
            g.party = new PARTY_DATA();
            for (Int32 i = 0; i < 4; i++)
            {
                PLAYER p = new PLAYER();
                p.info = new PLAYER_INFO((CharacterId)i, (CharacterSerialNumber)i, 0, 0, 1, (CharacterPresetId)i);
                g.player[(CharacterId)i] = p;
                g.party.member[i] = p;
            }
            FF9StateSystem.Common.FF9 = g;
        }

        static Boolean Line(String label, Func<String> f)
        {
            Stopwatch sw = Stopwatch.StartNew();
            String d = f();
            Boolean ok = d.Contains(" rows,") && !d.StartsWith("row ") && !d.StartsWith("threw") && !d.StartsWith("mutant ");
            Console.WriteLine(label + ": " + (ok ? "OK (" + d + ")" : "FAIL (" + d + ")") + "   [" + sw.ElapsedMilliseconds + " ms]");
            return ok;
        }

        static void FailingRows(Type t, String label, params Object[] extra)
        {
            MethodInfo rows = t.GetMethod("Rows", BindingFlags.NonPublic | BindingFlags.Static);
            Type rules = t.GetNestedType("Rules", BindingFlags.NonPublic) ?? t.GetNestedType("Rig", BindingFlags.NonPublic);
            if (rows == null || rules == null) { Console.WriteLine("  (" + label + ": no Rows/Rules to list)"); return; }
            List<String> fails = new List<String>();
            List<Object> a = new List<Object> { Activator.CreateInstance(rules, true) };
            a.AddRange(extra);
            a.Add(fails);
            try { rows.Invoke(null, a.ToArray()); } catch (Exception e) { Console.WriteLine("  " + label + " Rows threw " + e.InnerException); }
            Console.WriteLine("  " + label + " failing rows (" + fails.Count + "): " + String.Join(", ", fails.ToArray()));
        }

        static Int32 Main(String[] args)
        {
            Boolean listRows = Array.IndexOf(args, "rows") >= 0;
            if (listRows)
            {
                Int32 n = 0;
                AppDomain.CurrentDomain.FirstChanceException += (o, e) =>
                {
                    if (e.Exception.Message == "probe fault" || n++ >= 6) return;
                    Console.WriteLine("  FCE " + e.Exception.GetType().Name + ": " + e.Exception.Message + "\n" + new StackTrace(1, true));
                };
            }
            SeedBench();
            Int32 bad = 0;
            String d;
            if (!Line("world walk selftest", () => { NetSyncWorldWalk.SelfTest(out d); return d; })) bad++;
            if (!Line("seat bracket selftest", () => { NetSyncSeatBracket.SelfTest(out d); return d; })) bad++;
            if (!Line("guest menu selftest", () => { NetSyncGuestMenu.SelfTest(out d); return d; })) bad++;
            if (listRows)
            {
                FailingRows(typeof(NetSyncWorldWalk), "world walk");
                FailingRows(typeof(NetSyncGuestMenu), "guest menu");
            }
            if (Array.IndexOf(args, "gm1") >= 0)
                bad += Gm1Bench.Run();
            if (Array.IndexOf(args, "gm2") >= 0)   // s180 W1e the GM2 bench (the kind-2 gates and apply on bench PLAYERs)
                bad += Gm2Bench.Run();
            Console.WriteLine("failures=" + bad);
            return bad;
        }
    }
}
