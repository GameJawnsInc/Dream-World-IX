// s180 offline proof: HAND stub for ff9item.FF9Item_Achievement (Memoria/Data/ff9item.2.cs, private). The real switch reaches
// AchievementManager (the platform) and IncreaseMoonStoneCount. For every id outside its switch the real method does nothing, which is what
// this does; an id inside it throws, so no offline row can lean on a report the proof cannot make. check_stubs.py pins the case list.
using System;
using Memoria.Data;

public partial class ff9item
{
    private static void FF9Item_Achievement(RegularItem id, Int32 count)
    {
        switch (id)
        {
            case RegularItem.Excalibur:
            case RegularItem.ExcaliburII:
            case RegularItem.TheTower:
            case RegularItem.UltimaWeapon:
            case RegularItem.Hammer:
            case RegularItem.KainLance:
            case RegularItem.RuneClaws:
            case RegularItem.TigerRacket:
            case RegularItem.WhaleWhisker:
            case RegularItem.AngelFlute:
            case RegularItem.MaceOfZeus:
            case RegularItem.GastroFork:
            case RegularItem.Moonstone:
            case RegularItem.GenjiGloves:
            case RegularItem.GenjiHelmet:
            case RegularItem.GenjiArmor:
                throw new NotSupportedException("s180 offline stub: an achievement item");
        }
    }
}
