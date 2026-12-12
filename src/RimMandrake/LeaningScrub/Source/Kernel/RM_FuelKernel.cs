using System;
using System.Collections.Generic;

namespace RimMandrake.LeaningScrub
{
    // Ordered residual credits, in vanilla fuel units. Values come from plan.md's
    // material adapter; conservation is exact apart from floating point roundoff.
    public sealed class RM_FuelCredit
    {
        public string Material;
        public double Remaining;
        public double UnitsPerItem;
        public bool Premium;
    }

    public static class RM_FuelKernel
    {
        public static double Total(List<RM_FuelCredit> credits)
        {
            double sum=0; foreach(var s in credits)sum+=s.Remaining; return sum;
        }

        public static List<RM_FuelCredit> Copy(List<RM_FuelCredit> credits)
        {
            var copy=new List<RM_FuelCredit>(); foreach(var s in credits)copy.Add(new RM_FuelCredit {Material=s.Material,Remaining=s.Remaining,UnitsPerItem=s.UnitsPerItem,Premium=s.Premium}); return copy;
        }

        public static double Add(List<RM_FuelCredit> credits,string material,int count,double unitsPerItem,double capacity,double fuel,bool premium=false)
        {
            if(count<=0 || unitsPerItem<=0 || double.IsNaN(unitsPerItem) || double.IsInfinity(unitsPerItem))return 0;
            double accepted=Math.Max(0,Math.Min(count*unitsPerItem,capacity-fuel));
            Record(credits,material,accepted,unitsPerItem,premium); return accepted;
        }

        public static void Record(List<RM_FuelCredit> credits,string material,double accepted,double unitsPerItem,bool premium=false)
        {
            if(accepted<=0)return;
            if(credits.Count>0 && credits[credits.Count-1].Material==material && credits[credits.Count-1].UnitsPerItem==unitsPerItem && credits[credits.Count-1].Premium==premium)credits[credits.Count-1].Remaining+=accepted;
            else credits.Add(new RM_FuelCredit {Material=material,Remaining=accepted,UnitsPerItem=unitsPerItem,Premium=premium});
        }

        // Unknown initial fuel is plain, and predates all evidence-backed intake.
        // Returns consumed cane credit; callers integrate it for heat, never create fuel.
        public static double Consume(List<RM_FuelCredit> credits,double before,double amount)
        {
            amount=Math.Min(Math.Max(0,amount),Math.Max(0,before));
            double unknown=Math.Max(0,before-Total(credits)); amount=Math.Max(0,amount-unknown);
            double cane=0;
            while(amount>0 && credits.Count>0)
            {
                var s=credits[0]; double taken=Math.Min(amount,s.Remaining);
                if(s.Premium)cane+=taken;
                s.Remaining-=taken; amount-=taken;
                if(s.Remaining<=0)credits.RemoveAt(0);
            }
            return cane;
        }

        public static double HeatFactor(double cane,double total,double factor,bool enabled)
        {
            if(!enabled || total<=0 || double.IsNaN(total) || double.IsInfinity(total) || double.IsNaN(cane) || double.IsInfinity(cane) || double.IsNaN(factor) || double.IsInfinity(factor))return 1;
            return 1+Math.Max(0,Math.Min(1,cane/total))*(Math.Max(0,factor)-1);
        }

        public static bool Valid(List<RM_FuelCredit> credits,double fuel)
        {
            foreach(var s in credits)if(s==null || string.IsNullOrEmpty(s.Material) || s.Remaining<=0 || s.UnitsPerItem<=0 || double.IsNaN(s.Remaining) || double.IsInfinity(s.Remaining) || double.IsNaN(s.UnitsPerItem) || double.IsInfinity(s.UnitsPerItem))return false;
            return Total(credits)<=fuel+0.00001;
        }
    }
}
