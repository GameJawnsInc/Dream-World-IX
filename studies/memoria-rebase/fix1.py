A = "Assembly-CSharp/"
N = A + "Memoria/Netsync/"
SD, CL, DI, GL = N + "NetSyncSelfDress.cs", N + "NetSyncClient.cs", N + "NetSyncDiorama.cs", N + "NetSyncGuestLocal.cs"
MCF = A + "Global/fldmcf.cs"

FIXES = [
    # --- the lighting config: upstream made the rows classes, pre-shifts clr/shadowI at read, and hid the lookups ---
    (MCF, "    private static void GetLightDefaults(", "    internal static void GetLightDefaults(", 1),
    (MCF, "    private static DMSMapChar GetCharLightByModelID(", "    internal static DMSMapChar GetCharLightByModelID(", 1),
    (MCF, "    private static DMSMapLight GetLightByCharFloor(", "    internal static DMSMapLight GetLightByCharFloor(", 1),
    (SD, "fldmcf.ff9fieldMCFGetCharByID(", "fldmcf.GetCharLightByModelID(", 8),
    (SD, "used = row != null ? (Int32)row.Value.geoNo : DefaultMcfRow;", "used = row != null ? (Int32)row.geoNo : DefaultMcfRow;", 1),
    (SD, "stockDefault.Value.geoNo != mine.Value.geoNo || mine.Value.geoNo != 0xFFFF", "stockDefault.geoNo != mine.geoNo || mine.geoNo != 0xFFFF", 1),
    (SD, "            DMSMapChar c = default(DMSMapChar);\n", "            DMSMapChar c = new DMSMapChar();\n", 1),
    (SD, "            c.shadowI = shadowI;\n", "            c.shadowI = (Int16)(shadowI << 3);   // [rebase spike] as DMSMapChar.Read stores it now\n", 1),
    (SD, "            c.clr = new SByte[] { r, g, b };\n", "            c.clr = new Int16[] { (Int16)(r << 3), (Int16)(g << 3), (Int16)(b << 3) };\n", 1),
    (SD, "            DMSMapConf m = default(DMSMapConf);\n            m.DMSMapChar = chars;\n",
         "            DMSMapConf m = new DMSMapConf();\n            m.DMSMapChar = new List<DMSMapChar>(chars);\n", 1),
    (SD, "            SByte[] c = row.Value.clr;\n"
         "            return (Byte)(((Int32)c[0] + lr) << 3) + \",\" + (Byte)(((Int32)c[1] + lg) << 3) + \",\" + (Byte)(((Int32)c[2] + lb) << 3);\n",
         "            Int16[] c = row.clr;   // [rebase spike] pre-shifted at read now: the light terms are shifted here to match\n"
         "            return (Byte)(c[0] + (lr << 3)) + \",\" + (Byte)(c[1] + (lg << 3)) + \",\" + (Byte)(c[2] + (lb << 3));\n", 1),
    (CL, "                DMSMapConf? mcfPtr = FF9StateSystem.Field.FF9Field.loc.map.mcfPtr;\n"
         "                if (mcfPtr == null || _ghostRends == null)\n"
         "                    return;\n"
         "                DMSMapConf mcf = mcfPtr.Value;\n",
         "                DMSMapConf mcf = FF9StateSystem.Field.FF9Field.loc.map.mcfPtr;\n"
         "                if (mcf == null || _ghostRends == null)\n"
         "                    return;\n", 1),
    (CL, "                DMSMapLight? light = null;\n                DMSMapLight? ladder = null;\n",
         "                DMSMapLight light = null;\n                DMSMapLight ladder = null;\n", 1),
    (CL, "light = fldmcf.ff9fieldMCFGetLightByCharFloor(mcf, (Int32)lp.uid, ref floorNo);",
         "light = fldmcf.GetLightByCharFloor(mcf, (Int32)lp.uid, out floorNo);", 1),
    (CL, "fldmcf.ff9fieldMCFGetLightDefault(mcf, ref light, ref ladder);", "fldmcf.GetLightDefaults(mcf, out light, out ladder);", 1),
    (CL, "SByte[] charClr = mapChar.Value.clr;", "Int16[] charClr = mapChar.clr;", 1),
    (CL, "SByte[] lightClr = light != null ? light.Value.clr : new SByte[4];", "Int16[] lightClr = light != null ? light.clr : new Int16[4];", 1),
    (CL, "Byte r = (Byte)((Int32)charClr[0] + (Int32)lightClr[0] << 3);   // engine-exact: (char+light)<<3",
         "Byte r = (Byte)(charClr[0] + lightClr[0]);   // engine-exact: char+light ([rebase spike] both pre-shifted at read now)", 1),
    (CL, "Byte gr = (Byte)((Int32)charClr[1] + (Int32)lightClr[1] << 3);", "Byte gr = (Byte)(charClr[1] + lightClr[1]);", 1),
    (CL, "Byte b = (Byte)((Int32)charClr[2] + (Int32)lightClr[2] << 3);", "Byte b = (Byte)(charClr[2] + lightClr[2]);", 1),

    # --- the script entries: Byte[][] -> List<Byte[]>, cSeqOfs -> UID_OFFSET_SEQ, EBin.s1 -> currentObject, evtPtr gone ---
    (SD, "            Byte[][] all = ee.allObjsEBData;\n", "            List<Byte[]> all = ee.allObjsEBData;\n", 1),
    (SD, "        private static Byte[][] _defOwner;", "        private static List<Byte[]> _defOwner;", 1),
    (SD, "all.Length", "all.Count", 3),
    (GL, "            Byte[][] all = ee.allObjsEBData;\n", "            System.Collections.Generic.List<Byte[]> all = ee.allObjsEBData;\n", 1),
    (GL, "f.Entry < all.Length", "f.Entry < all.Count", 1),
    (GL, "EventEngine.cSeqOfs", "EventEngine.UID_OFFSET_SEQ", 3),
    (N + "NetSyncGuestLocal.SelfTest.cs", "EventEngine.cSeqOfs", "EventEngine.UID_OFFSET_SEQ", 3),
    (A + "Memoria/Harness/StoryTrace.cs", "Obj o = EBin.s1;", "Obj o = EBin.currentObject;", 1),
    (A + "Global/ff9/ff9.cs", "Memoria.Netsync.NetSyncClient.FpAtWorldSeam(MapNo, map.evtPtr);",
         "Memoria.Netsync.NetSyncClient.FpAtWorldSeam(MapNo, Memoria.Netsync.NetSyncClient.FlattenEventEntries(EventEngineUtils.EntryData));", 1),
    (CL, "        internal static void FpAtWorldSeam(Int32 mapNo, Byte[] evt)\n",
         "        // [rebase spike] upstream v2026.11.09 dropped map.evtPtr (the merged .eb is kept per entry now): the fingerprint's dispatcher\n"
         "        // component reads the entries end to end instead. A SEMANTIC port, unproven -- both peers must run this engine.\n"
         "        internal static Byte[] FlattenEventEntries(System.Collections.Generic.List<Byte[]> entries)\n"
         "        {\n"
         "            if (entries == null)\n"
         "                return null;\n"
         "            Int32 n = 0;\n"
         "            for (Int32 i = 0; i < entries.Count; i++)\n"
         "                n += entries[i] != null ? entries[i].Length : 0;\n"
         "            Byte[] flat = new Byte[n];\n"
         "            Int32 at = 0;\n"
         "            for (Int32 i = 0; i < entries.Count; i++)\n"
         "            {\n"
         "                if (entries[i] == null)\n"
         "                    continue;\n"
         "                Buffer.BlockCopy(entries[i], 0, flat, at, entries[i].Length);\n"
         "                at += entries[i].Length;\n"
         "            }\n"
         "            return flat;\n"
         "        }\n"
         "\n"
         "        internal static void FpAtWorldSeam(Int32 mapNo, Byte[] evt)\n", 1),

    # --- the world slice height takes `out` now ---
    (N + "NetSyncWorldGhost.cs", "ff9.w_movementGetSliceHeight(ff9.w_moveCHRStatus[1].slice_type, id, ref imd)",
         "ff9.w_movementGetSliceHeight(ff9.w_moveCHRStatus[1].slice_type, id, out imd)", 1),

    # --- the per-category kill counts: Int16[] -> EntryCollection<EnemyCategoryToken, Int16> ---
    (DI, "        private static Int16[] _categoryKills;", "        private static Dictionary<EnemyCategoryToken, Int16> _categoryKills;", 1),
    (DI, "_categoryKills = (Int16[])ff9.categoryKillCount.Clone();",
         "_categoryKills = new Dictionary<EnemyCategoryToken, Int16>(ff9.categoryKillCount);", 1),
    (DI, "                Array.Copy(_categoryKills, ff9.categoryKillCount, _categoryKills.Length);\n",
         "                ff9.categoryKillCount.Clear();\n"
         "                foreach (KeyValuePair<EnemyCategoryToken, Int16> ck in _categoryKills)\n"
         "                    ff9.categoryKillCount[ck.Key] = ck.Value;\n", 1),
    (DI, "Int16 cat0 = ff9.categoryKillCount != null && ff9.categoryKillCount.Length > 0 ? ff9.categoryKillCount[0] : (Int16)0;",
         "Int16 cat0 = ff9.categoryKillCount != null ? ff9.categoryKillCount[(EnemyCategoryToken)0] : (Int16)0;", 1),
    (DI, "                if (ff9.categoryKillCount != null && ff9.categoryKillCount.Length > 0)\n"
         "                    ff9.categoryKillCount[0] = (Int16)(cat0 + 77);\n",
         "                if (ff9.categoryKillCount != null)\n"
         "                    ff9.categoryKillCount[(EnemyCategoryToken)0] = (Int16)(cat0 + 77);\n", 1),
    (DI, "ff9.categoryKillCount == null || ff9.categoryKillCount.Length == 0 || ff9.categoryKillCount[0] == cat0;",
         "ff9.categoryKillCount == null || ff9.categoryKillCount[(EnemyCategoryToken)0] == cat0;", 1),
]
