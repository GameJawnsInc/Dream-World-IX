// s179 offline proof stubs: the minimum Assembly-CSharp surface the pure netsync cores read. Shapes copied from the clone (c716e1fa + stack).
using System;
using System.Collections.Generic;
using Memoria.Data;
namespace Assets.Sources.Scripts.UI.Common { internal static class _StubNs { } }
namespace Assets.Scripts.Common { internal static class _StubNs { } }
namespace Assets.SiliconSocial { internal static class _StubNs { } }
namespace UnityEngine
{
    public struct Vector3
    {
        public Single x, y, z;
        public Vector3(Single x, Single y, Single z) { this.x = x; this.y = y; this.z = z; }
        public static Vector3 zero => new Vector3(0, 0, 0);
        public static Vector3 operator +(Vector3 a, Vector3 b) => new Vector3(a.x + b.x, a.y + b.y, a.z + b.z);
        public static Vector3 operator -(Vector3 a, Vector3 b) => new Vector3(a.x - b.x, a.y - b.y, a.z - b.z);
        public static Vector3 operator *(Vector3 a, Single d) => new Vector3(a.x * d, a.y * d, a.z * d);
        public static Vector3 operator *(Single d, Vector3 a) => new Vector3(a.x * d, a.y * d, a.z * d);
        public static Boolean operator ==(Vector3 a, Vector3 b) => (a - b).sqrMagnitude < 9.99999944E-11f;
        public static Boolean operator !=(Vector3 a, Vector3 b) => !(a == b);
        public override Boolean Equals(Object o) => o is Vector3 v && v.x == x && v.y == y && v.z == z;
        public override Int32 GetHashCode() => x.GetHashCode() ^ (y.GetHashCode() << 2) ^ (z.GetHashCode() >> 2);
        public Single sqrMagnitude => x * x + y * y + z * z;
        public Single magnitude => (Single)Math.Sqrt(sqrMagnitude);
        public override String ToString() => String.Format("({0:F1}, {1:F1}, {2:F1})", x, y, z);
    }
    public struct Quaternion
    {
        public Single x, y, z, w;
        public Quaternion(Single x, Single y, Single z, Single w) { this.x = x; this.y = y; this.z = z; this.w = w; }
        public static Quaternion identity => new Quaternion(0, 0, 0, 1);
        public static Single Dot(Quaternion a, Quaternion b) => a.x * b.x + a.y * b.y + a.z * b.z + a.w * b.w;
        public static Boolean operator ==(Quaternion a, Quaternion b) => Dot(a, b) > 0.999999f;
        public static Boolean operator !=(Quaternion a, Quaternion b) => !(a == b);
        public override Boolean Equals(Object o) => o is Quaternion q && q.x == x && q.y == y && q.z == z && q.w == w;
        public override Int32 GetHashCode() => x.GetHashCode() ^ (y.GetHashCode() << 2) ^ (z.GetHashCode() >> 2) ^ (w.GetHashCode() >> 1);
        // managed stand-in for Unity's icall Slerp (shortest arc, normalized)
        public static Quaternion Slerp(Quaternion a, Quaternion b, Single t)
        {
            t = t < 0 ? 0 : (t > 1 ? 1 : t);
            Double d = Dot(a, b);
            if (d < 0) { b = new Quaternion(-b.x, -b.y, -b.z, -b.w); d = -d; }
            Double wa, wb;
            if (d > 0.9995) { wa = 1 - t; wb = t; }
            else { Double th = Math.Acos(d), s = Math.Sin(th); wa = Math.Sin((1 - t) * th) / s; wb = Math.Sin(t * th) / s; }
            Double qx = wa * a.x + wb * b.x, qy = wa * a.y + wb * b.y, qz = wa * a.z + wb * b.z, qw = wa * a.w + wb * b.w;
            Double n = Math.Sqrt(qx * qx + qy * qy + qz * qz + qw * qw);
            return new Quaternion((Single)(qx / n), (Single)(qy / n), (Single)(qz / n), (Single)(qw / n));
        }
        public static Quaternion Euler(Single ex, Single ey, Single ez)
        {
            Double r = Math.PI / 180.0, cx = Math.Cos(ex * r / 2), sx = Math.Sin(ex * r / 2), cy = Math.Cos(ey * r / 2), sy = Math.Sin(ey * r / 2),
                cz = Math.Cos(ez * r / 2), sz = Math.Sin(ez * r / 2);
            // Unity order: Z, X, Y (yaw applied last)
            return new Quaternion((Single)(cy * sx * cz + sy * cx * sz), (Single)(sy * cx * cz - cy * sx * sz), (Single)(cy * cx * sz - sy * sx * cz),
                (Single)(cy * cx * cz + sy * sx * sz));
        }
        public static Single Angle(Quaternion a, Quaternion b)
        {
            Single d = Math.Min(Math.Abs(Dot(a, b)), 1f);
            return d > 0.999999f ? 0f : (Single)(Math.Acos(d) * 2.0 * 180.0 / Math.PI);
        }
    }
}
namespace Memoria.Speedrun { internal static class _StubNs { } }
namespace Memoria.Scripts { internal static class _StubNs { } }
namespace Memoria.Assets { internal static class _StubNs { } }
namespace Memoria.Scenes { internal static class _StubNs { } }
namespace FF9 { internal static class _StubNs { } }
namespace SiliconStudio { internal static class _StubNs { } }
namespace NCalc { internal static class _StubNs { } } namespace Memoria.Database { internal static class _StubNs { } }
