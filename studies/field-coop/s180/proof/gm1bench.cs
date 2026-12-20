// s179 GM1 feasibility probe (NOT a design row): decision 27's apply, run on a BENCH host PLAYER with the clone's VERBATIM
// ff9abil.FF9Abil_SetEnableSA / ff9play.FF9Play_Update / ff9abil.CalculateGemsPlayer / PLAYER.GetActiveSupportAbilityPoint.
// ff9abil's static ctor (CSV loads through AssetManager) is NOT extracted: the bench seeds _FF9Abil_SaData / _PaData / _SaFeature.
using System;
using System.Collections.Generic;
using FF9;
using Memoria.Data;

namespace S179Proof
{
    static class Gm1Bench
    {
        static PLAYER Bench(Int32 id, UInt32 stones)
        {
            PLAYER p = new PLAYER();
            p.info = new PLAYER_INFO((CharacterId)id, (CharacterSerialNumber)id, 0, 0, 1, (CharacterPresetId)id);
            p.Name = "bench" + id;
            p.basis.max_capa = (Byte)stones;
            p.basis.capa = (Byte)stones;
            p.basis.max_hp = 500; p.basis.max_mp = 50;
            p.cur.hp = 400; p.cur.mp = 40;
            p.pa = new Int32[8];
            for (Int32 i = 0; i < 5; i++) p.equip[i] = RegularItem.NoItem;   // unequipped: ff9item / ff9equip tables stay out of the bench
            return p;
        }

        static String Fp(PLAYER p)
        {
            List<Int32> sa = new List<Int32>();
            foreach (SupportAbility s in p.saExtended) sa.Add((Int32)s);
            sa.Sort();
            return "sa[" + String.Join(",", sa.ConvertAll(x => x.ToString()).ToArray()) + "] bits=" + p.sa[0].ToString("x") + "/" + p.sa[1].ToString("x")
                   + " capa=" + p.cur.capa + "/" + p.max.capa + " hp=" + p.cur.hp + "/" + p.max.hp;
        }

        // decision 27: membership writes, then FF9Play_Update ONCE; TW1 set == after, TW2 the load-wipe equation
        static String Apply(PLAYER p, HashSet<SupportAbility> before, HashSet<SupportAbility> after)
        {
            foreach (SupportAbility s in before) if (!after.Contains(s) && !p.saForced.Contains(s)) ff9abil.FF9Abil_SetEnableSA(p, s, false);
            foreach (SupportAbility s in after) if (!before.Contains(s)) ff9abil.FF9Abil_SetEnableSA(p, s, true);
            ff9play.FF9Play_Update(p);
            Boolean tw1 = p.saExtended.SetEquals(after);
            Boolean tw2 = p.cur.capa == p.max.capa - p.GetActiveSupportAbilityPoint();
            return (tw1 ? "" : "TW1 ") + (tw2 ? "" : "TW2 ");
        }

        internal static Int32 Run()
        {
            SupportAbility a = (SupportAbility)0, b = (SupportAbility)1, c = (SupportAbility)2;   // ids only: the bench's own gem table
            ff9abil._FF9Abil_SaData = new Dictionary<SupportAbility, CharacterAbilityGems>
            {
                { a, new CharacterAbilityGems { Id = a, GemsCount = 3, Boosted = new List<SupportAbility>() } },
                { b, new CharacterAbilityGems { Id = b, GemsCount = 5, Boosted = new List<SupportAbility>() } },
                { c, new CharacterAbilityGems { Id = c, GemsCount = 9, Boosted = new List<SupportAbility>() } },
            };
            ff9abil._FF9Abil_SaFeature = new Dictionary<SupportAbility, SupportingAbilityFeature>
            {
                { a, new SupportingAbilityFeature() }, { b, new SupportingAbilityFeature() }, { c, new SupportingAbilityFeature() },
            };
            ff9abil._FF9Abil_PaData = new Dictionary<CharacterPresetId, CharacterAbility[]>();
            Int32 bad = 0;
            PLAYER host = Bench(2, 10), guest = Bench(2, 10);
            ff9play.FF9Play_Update(host); ff9play.FF9Play_Update(guest);
            String g0 = Fp(guest), h0 = Fp(host);
            // 1. enable a (3 stones): the host's copy moves by exactly the bit and the capa; the guest's copy does not move
            String trip = Apply(host, new HashSet<SupportAbility>(), new HashSet<SupportAbility> { a });
            String h1 = Fp(host);
            Boolean ok1 = trip == "" && host.cur.capa == 7 && (host.sa[0] & 1u) == 1u && Fp(guest) == g0 && host.cur.hp == 400;
            Console.WriteLine("gm1 bench apply +a: " + (ok1 ? "OK" : "FAIL") + "  host " + h0 + " -> " + h1 + "; guest unchanged=" + (Fp(guest) == g0));
            if (!ok1) bad++;
            // 2. swap a -> b (5 stones): one call, the membership and the capa
            trip = Apply(host, new HashSet<SupportAbility> { a }, new HashSet<SupportAbility> { b });
            Boolean ok2 = trip == "" && host.cur.capa == 5 && (host.sa[0] & 3u) == 2u;
            Console.WriteLine("gm1 bench apply a->b: " + (ok2 ? "OK" : "FAIL") + "  " + Fp(host));
            if (!ok2) bad++;
            // 3. the tripwire is observable offline: b+c = 14 stones > 10, CalculateGemsPlayer drops one, TW1 fires
            trip = Apply(host, new HashSet<SupportAbility> { b }, new HashSet<SupportAbility> { b, c });
            Boolean ok3 = trip.Contains("TW1");
            Console.WriteLine("gm1 bench over-stones trips TW1: " + (ok3 ? "OK" : "FAIL") + "  (" + trip.Trim() + ") " + Fp(host));
            if (!ok3) bad++;
            return bad;
        }
    }
}
