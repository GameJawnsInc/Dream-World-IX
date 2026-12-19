// s179 offline proof: HAND stubs for the game/Unity surface the extracted members touch. Shapes follow the clone; behaviour is a bench:
// settable statics the proof's main seeds (FF9StateSystem.Common.FF9 etc.). Anything a selftest must not reach throws "stub".
using System;
using System.Collections.Generic;
using Memoria.Data;

public class PersistenSingleton<T> where T : class, new()
{
    private static T _inst;
    public static T Instance { get { return _inst ?? (_inst = new T()); } set { _inst = value; } }
}
public class QuitUI { }
public static class AutoSplitterPipe { public static void SignalFieldChange() { } }
public class CommonState { public FF9StateGlobal FF9; }
public class EventState
{
    public Byte[] gEventGlobal = new Byte[2048];
    public Int32 gStepCount;
    public Dictionary<BattleAbilityId, Int32> gAbilityUsage = new Dictionary<BattleAbilityId, Int32>();
    public Dictionary<Int32, List<Int32>> gScriptVector = new Dictionary<Int32, List<Int32>>();
    public Dictionary<Int32, Dictionary<Int32, Int32>> gScriptDictionary = new Dictionary<Int32, Dictionary<Int32, Int32>>();
}
public class FF9StateSystem
{
    public static CommonState Common = new CommonState();
    public static EventState EventState = new EventState();
    public static AchievementState Achievement = new AchievementState();
    public static MiniGameState MiniGame = new MiniGameState();
    public static ISharedDataSerializer Serializer;
    public Byte mode;
}
namespace Memoria.Harness { public static class HarnessAgent { public static Boolean Active; } }
public static class FF9Define { public const Int32 FLDSCRPT_EVTNO_ENDING = 16000; }
public class EventInput
{
    public const UInt32 Select = 1u, Start = 8u, Up = 0x10u, Right = 0x20u, Down = 0x40u, Left = 0x80u, L2 = 0x100u, R2 = 0x200u, L1 = 0x400u, R1 = 0x800u,
        Triangle = 0x1000u, Circle = 0x2000u, Cross = 0x4000u, Square = 0x8000u, Cancel = 0x10000u, Confirm = 0x20000u, MenuControl = 0x40000u,
        Special = 0x80000u, LeftBumper = 0x100000u, RightBumper = 0x200000u, LeftTrigger = 0x400000u, RightTrigger = 0x800000u, Menu = 0x1000000u,
        NaviControl = 0x2000000u;
}
public class AbilityUI { public enum AbilityType { NoDraw, Unknow, CantSpell, CantDisable, Enable, Selected, Max } }
namespace Memoria
{
    public sealed partial class Configuration
    {
        public static class Interface { public static Single FadeDuration = 0.25f; }
        public static class Graphics { public static Int32 WorldTPS = 0; }
    }
}
// FF9StateGlobal's real ctor (Global/ff9/State/FF9StateGlobal.cs) also builds charArray, Frogs and the kill counters (FF9Char, FrogHandler,
// EntryCollection: out of the proof's reach); this ctor builds exactly the five holders the netsync proofs read, in the real ctor's order.
public partial class FF9StateGlobal
{
    public FF9StateGlobal()
    {
        this.player = new Dictionary<CharacterId, PLAYER>();
        this.party = new PARTY_DATA();
        this.item = new List<FF9ITEM>();
        this.rare_item_obtained = new HashSet<Int32>();
        this.rare_item_used = new HashSet<Int32>();
    }
}
namespace Memoria
{
    public sealed partial class Configuration
    {
        public static class Battle { public static Int32 LockEquippedAbilities = 0; }
    }
}
