// s180 GM2 bench (`proof.exe gm2`): the host half of rung 2 on BENCH host PLAYERs, through the clone's own kind-2 gates
// (NetSyncGuestMenu.HostEqGatesImpl) and apply (HostApplyEqImpl), quiet (say = false, through reflection: no log line is spent), over the clone's
// VERBATIM ff9feqp.FF9FEqp_UpdateSA / ff9play.FF9Play_Update / the bag twins. The bench seeds its own item table, stat table, parameter table and
// an ability table with no passives (no SA sweep: GM2-CASCADE's half is a selftest row). Every apply runs in its own GmEqWorld whose roster holds
// the bench PLAYER; nothing here reads or writes FF9StateSystem except the last line, which compares the twin with stock on a swapped bag.
using System;
using System.Collections.Generic;
using System.Reflection;
using FF9;
using Memoria.Data;
using Memoria.Netsync;

namespace S179Proof
{
    static class Gm2Bench
    {
        const Int32 Sword = 1, HatA = 10, HatB = 11, Armor = 13, Boots = 14, N = 255;
        const Int32 Char = 2;
        const Int32 Stack = 12;   // the twin-vs-stock line's ids stay outside stock's achievement switch (14 is The Tower there)

        static readonly MethodInfo GatesImpl = typeof(NetSyncGuestMenu).GetMethod("HostEqGatesImpl", BindingFlags.NonPublic | BindingFlags.Static);
        static readonly MethodInfo ApplyImpl = typeof(NetSyncGuestMenu).GetMethod("HostApplyEqImpl", BindingFlags.NonPublic | BindingFlags.Static);

        static Int32 Const(String name)
        {
            return (Int32)typeof(NetSyncGuestMenu).GetField(name, BindingFlags.NonPublic | BindingFlags.Static).GetValue(null);
        }

        static FF9ITEM_DATA Item(ItemType type)
        {
            FF9ITEM_DATA d = new FF9ITEM_DATA();
            d.equip = UInt64.MaxValue;
            d.type = type;
            d.ability = new Int32[0];
            d.bonus = 0;
            d.armor_id = -1;
            return d;
        }

        static void Seed()
        {
            ff9item._FF9Item_Data = new Dictionary<RegularItem, FF9ITEM_DATA>
            {
                { (RegularItem)Sword, Item(ItemType.Weapon) }, { (RegularItem)HatA, Item(ItemType.Helmet) }, { (RegularItem)HatB, Item(ItemType.Helmet) },
                { (RegularItem)Armor, Item(ItemType.Armor) }, { (RegularItem)Boots, Item(ItemType.Accessory) },
            };
            ff9equip.ItemStatsData = new Dictionary<Int32, ItemStats> { { 0, new ItemStats() } };
            ff9abil._FF9Abil_SaData = new Dictionary<SupportAbility, CharacterAbilityGems>();
            ff9abil._FF9Abil_SaFeature = new Dictionary<SupportAbility, SupportingAbilityFeature>();
            ff9abil._FF9Abil_PaData = new Dictionary<CharacterPresetId, CharacterAbility[]>();
            CharacterParameter cp = new CharacterParameter();
            cp.Id = (CharacterId)Char;
            cp.SerialNumberFormula = "bench";
            ff9play.CharacterParameterList = new Dictionary<CharacterId, CharacterParameter> { { (CharacterId)Char, cp } };
        }

        class Rig
        {
            public PLAYER P;
            public NetSyncGuestMenu.GmEqWorld W;
            public NetSyncGuestMenu.GmSaFacts F;
            public NetSyncGuestMenu.GmEqBenchFx Fx = new NetSyncGuestMenu.GmEqBenchFx();
        }

        static Rig Bench(Int32[] gear, params Int32[] bag)
        {
            Rig g = new Rig();
            PLAYER p = new PLAYER();
            p.info = new PLAYER_INFO((CharacterId)Char, (CharacterSerialNumber)0, 0, 0, 1, (CharacterPresetId)Char);
            p.Name = "gm2bench";
            p.basis.max_hp = 500; p.basis.max_mp = 50; p.basis.max_capa = 10; p.basis.capa = 10;
            p.cur.hp = 400; p.cur.mp = 40;
            p.pa = new Int32[8];
            for (Int32 s = 0; s < 5; s++) p.equip[s] = (RegularItem)gear[s];
            ff9play.FF9Play_Update(p);
            g.P = p;
            g.W = new NetSyncGuestMenu.GmEqWorld();
            g.W.Bag = new List<FF9ITEM>();
            for (Int32 k = 0; k + 1 < bag.Length; k += 2) g.W.Bag.Add(new FF9ITEM((RegularItem)bag[k], (Byte)bag[k + 1]));
            g.W.Roster = new List<PLAYER> { p };
            g.W.Gil = 500;
            g.W.RareItemObtained = new HashSet<Int32>();
            g.W.RareItemUsed = new HashSet<Int32>();
            g.W.PartyMember = new PLAYER[] { p, null, null, null };
            g.F = new NetSyncGuestMenu.GmSaFacts();
            g.F.CapsOn = true;
            g.F.ApplyMask = 0x03;
            g.F.GMode = 1;
            g.F.UiState = UIManager.UIState.Equip;
            g.F.Party = g.W.PartyMember;
            return g;
        }

        static NetSyncGuestMenu.GmRingEntry Entry(Int32[] before, Int32[] after, Byte flags)
        {
            NetSyncGuestMenu.GmRingEntry e = new NetSyncGuestMenu.GmRingEntry();
            e.Seq = 1;
            e.Kind = 2;
            e.CharId = Char;
            e.Flags = flags;
            e.Before = before;
            e.After = after;
            return e;
        }

        static Byte Gates(Rig g, NetSyncGuestMenu.GmRingEntry e)
        {
            return (Byte)GatesImpl.Invoke(null, new Object[] { g.F, g.P, g.W, e, 0, false });
        }

        static Byte Apply(Rig g, NetSyncGuestMenu.GmRingEntry e, Int32 check, Int32 mut, out String why)
        {
            Func<String, PLAYER, Int64> serial = (f, q) => 3;
            Object[] a = { g.P, g.W, e, g.Fx, serial, check, mut, false, null, null };
            ApplyImpl.Invoke(null, a);
            why = (String)a[9];
            return (Byte)a[8];
        }

        static String Fp(Rig g)
        {
            String t = "equip=";
            for (Int32 s = 0; s < 5; s++) t += (Int32)g.P.equip[s] + (s < 4 ? "," : "");
            t += " bag=";
            foreach (FF9ITEM r in g.W.Bag) t += (Int32)r.id + ":" + r.count + " ";
            return t.TrimEnd() + " serial=" + (Int32)g.P.info.serial_no;
        }

        static Int32 Total(Rig g, Int32 id)
        {
            Int32 n;
            NetSyncGuestMenu.EqConserveOf(g.W.Bag, g.W.Roster).TryGetValue((RegularItem)id, out n);
            return n;
        }

        static Int32 bad;

        static void Say(String label, Boolean ok, String detail)
        {
            Console.WriteLine("gm2 bench " + label + ": " + (ok ? "OK" : "FAIL") + "  " + detail);
            if (!ok) bad++;
        }

        internal static Int32 Run()
        {
            bad = 0;
            Seed();
            Int32[] g0 = { Sword, HatA, N, Armor, N };
            String why;
            // 1. +E1: boots onto the empty accessory (the s168 E1 plan's shape)
            Rig a = Bench(g0, Boots, 1);
            Int32[] plusBoots = { Sword, HatA, N, Armor, Boots };
            Byte ga = Gates(a, Entry(g0, plusBoots, 0));
            Byte ra = Apply(a, Entry(g0, plusBoots, 0), 0, 0, out why);
            Say("apply +E1", ga == 0xFF && ra == 0 && a.P.equip[4] == (RegularItem)Boots && a.W.Bag[0].count == 0 && Total(a, Boots) == 1, Fp(a));
            // 2. a swap: hat A back to the bag, hat B out of it
            Rig b = Bench(g0, HatB, 1);
            Int32[] swap = { Sword, HatB, N, Armor, N };
            Byte rb = Apply(b, Entry(g0, swap, 0), 0, 0, out why);
            Say("apply swap", rb == 0 && Total(b, HatA) == 1 && Total(b, HatB) == 1 && b.W.Bag.Count == 2 && b.W.Bag[1].id == (RegularItem)HatA, Fp(b));
            // 3. an Off of the hat
            Rig c = Bench(g0);
            Int32[] off = { Sword, N, N, Armor, N };
            Byte rc = Apply(c, Entry(g0, off, 0), 0, 0, out why);
            Say("apply off", rc == 0 && c.P.equip[1] == RegularItem.NoItem && c.W.Bag.Count == 1 && c.W.Bag[0].count == 1, Fp(c));
            // 4. a multi-slot Optimize (flags b0): ONE entry, both slots, totals equal
            Rig d = Bench(g0, HatB, 1, Boots, 1);
            Int32[] opt = { Sword, HatB, N, Armor, Boots };
            Byte rd = Apply(d, Entry(g0, opt, 0x01), 0, 0, out why);
            Say("apply multi-slot optimize", rd == 0 && d.P.equip[1] == (RegularItem)HatB && d.P.equip[4] == (RegularItem)Boots && Total(d, HatA) == 1
                && Total(d, HatB) == 1 && Total(d, Boots) == 1, Fp(d));
            // 5. BAG_FULL: an Off onto 99 hats
            Rig e = Bench(g0, HatA, 99);
            Byte ge = Gates(e, Entry(g0, off, 0));
            Say("gates bag_full", ge == 17, "answer " + ge + " " + Fp(e));
            // 6. GONE: boots the bag lacks
            Rig f = Bench(g0);
            Byte gf = Gates(f, Entry(g0, plusBoots, 0));
            Say("gates gone", gf == 16, "answer " + gf + " " + Fp(f));
            // 7. the mint: with the remove twin's 0 ignored (stock's bare Change) the not-owned boots mint; TWE1 fires and the apply rolls back
            Rig h = Bench(g0, HatB, 0);
            String h0 = Fp(h);
            Byte rh = Apply(h, Entry(g0, plusBoots, 0), 0, Const("EqApplyMutBareChange"), out why);
            Say("mint mutant trips TWE1", rh == 12 && why.Contains("TWE1") && Fp(h) == h0, "(" + why + ") " + Fp(h));
            // 8. the rollback in place: a batch that reused a hole before its abort puts the same FF9ITEM objects back with their ids and counts
            Rig k = Bench(g0, HatB, 0);
            FF9ITEM hole = k.W.Bag[0];
            Int32[] both = { Sword, N, N, Armor, Boots };
            Byte rk = Apply(k, Entry(g0, both, 0), 0, 0, out why);
            Say("rollback in place", rk == 12 && why == "remove" && ReferenceEquals(k.W.Bag[0], hole) && hole.id == (RegularItem)HatB && hole.count == 0
                && k.W.Bag.Count == 1 && k.P.equip[1] == (RegularItem)HatA, "(" + why + ") " + Fp(k));
            // 9. the bag twin against stock: FF9Item_Add over FF9.item swapped for a scratch list, against the twin over an identical one
            FF9StateGlobal ff9 = FF9StateSystem.Common.FF9;
            List<FF9ITEM> keep = ff9.item, s1 = new List<FF9ITEM> { new FF9ITEM((RegularItem)HatB, 0), new FF9ITEM((RegularItem)Stack, 98) },
                          s2 = new List<FF9ITEM> { new FF9ITEM((RegularItem)HatB, 0), new FF9ITEM((RegularItem)Stack, 98) };
            Int32 x1, x2, y1, y2;
            try
            {
                ff9.item = s1;
                x1 = ff9item.FF9Item_Add((RegularItem)HatA, 1);
                y1 = ff9item.FF9Item_Add((RegularItem)Stack, 5);
            }
            finally
            {
                ff9.item = keep;
            }
            x2 = NetSyncGuestMenu.EqBagOps.Add(s2, (RegularItem)HatA, 1, null);
            y2 = NetSyncGuestMenu.EqBagOps.Add(s2, (RegularItem)Stack, 5, null);
            Boolean same = x1 == x2 && y1 == y2 && s1.Count == s2.Count;
            for (Int32 i = 0; same && i < s1.Count; i++) same = s1[i].id == s2[i].id && s1[i].count == s2[i].count;
            Say("bag twin matches stock", same && x1 == 1 && y1 == 1 && s2[0].id == (RegularItem)HatA, "hole reuse + 99 clamp: " + x1 + "/" + y1);
            return bad;
        }
    }
}
