#include <stdio.h>
#include <stdint.h>
#include <pthread.h>
typedef uint64_t u64; typedef unsigned __int128 u128;
static uint8_t flo[256];
static uint8_t C0[]={2,50,82,98,146,194}; enum{NN0=6};
static uint8_t C1[]={16,32,64,112,128,176,208,224}; enum{NN1=8};
static uint8_t C2[]={4,52,84,100,148,164,196}; enum{NN2=7};
static uint8_t C3[]={16,32,64,112,128,176,208,224}; enum{NN3=8};
static uint8_t C4[]={16,32,64,112,128,176,208,224}; enum{NN4=8};
static uint8_t C5[]={28,44,76,140}; enum{NN5=4};
static uint8_t C6[]={1,49,81,97,145,161,193}; enum{NN6=7};
static uint8_t C7[]={13}; enum{NN7=1};
static uint8_t C8[]={1,49,81,97,145,161,193}; enum{NN8=7};
static uint8_t C9[]={4,52,84,100,148,164,196}; enum{NN9=7};
static uint8_t C10[]={1,49,81,97,145,161,193}; enum{NN10=7};
static uint8_t C11[]={13}; enum{NN11=1};
static uint8_t C12[]={2,50,82,98,146,194}; enum{NN12=6};
static uint8_t C13[]={2,50,82,98,146,194}; enum{NN13=6};
static uint8_t C14[]={1,49,81,97,145,161,193}; enum{NN14=7};
static uint8_t C15[]={1,49,81,97,145,161,193}; enum{NN15=7};
static uint8_t C16[]={16,32,64,112,128,176,208,224}; enum{NN16=8};
static uint8_t lowf[24]={12,0,4,0,1,0,0,5,1,5,4,8,7,2,4,0,7,9,6,1,9,1,6,12};
static const u128 MUL=((u128)0x2360ed051fc65da4ULL<<64)|0x4385df649fccf645ULL;
#define SM(s) ({u64 _z;(s)+=0x9e3779b97f4a7c15ULL;_z=(s);_z=(_z^(_z>>30))*0xbf58476d1ce4e5b9ULL;_z=(_z^(_z>>27))*0x94d049bb133111ebULL;_z^(_z>>31);})
static volatile int found=0;
#define NT 8
static void* work(void*p){long tid=(long)p; long combo=0;
u64 basis=0xcbf29ce484222325ULL,PR=0x100000001b3ULL; uint8_t m[17];
for(int i0=0;i0<NN0;i0++){m[0]=C0[i0];u64 h0=(basis^m[0])*PR;
for(int i1=0;i1<NN1;i1++){m[1]=C1[i1];u64 h1=(h0^m[1])*PR;
for(int i2=0;i2<NN2;i2++){ if((combo++%NT)!=tid)continue; m[2]=C2[i2];u64 h2=(h1^m[2])*PR;
for(int i3=0;i3<NN3;i3++){m[3]=C3[i3];u64 h3=(h2^m[3])*PR;
for(int i4=0;i4<NN4;i4++){m[4]=C4[i4];u64 h4=(h3^m[4])*PR;
for(int i5=0;i5<NN5;i5++){m[5]=C5[i5];u64 h5=(h4^m[5])*PR;
for(int i6=0;i6<NN6;i6++){m[6]=C6[i6];u64 h6=(h5^m[6])*PR;
for(int i7=0;i7<NN7;i7++){m[7]=C7[i7];u64 h7=(h6^m[7])*PR;
for(int i8=0;i8<NN8;i8++){m[8]=C8[i8];u64 h8=(h7^m[8])*PR;
for(int i9=0;i9<NN9;i9++){m[9]=C9[i9];u64 h9=(h8^m[9])*PR;
for(int i10=0;i10<NN10;i10++){m[10]=C10[i10];u64 h10=(h9^m[10])*PR;
for(int i11=0;i11<NN11;i11++){m[11]=C11[i11];u64 h11=(h10^m[11])*PR;
for(int i12=0;i12<NN12;i12++){m[12]=C12[i12];u64 h12=(h11^m[12])*PR;
for(int i13=0;i13<NN13;i13++){m[13]=C13[i13];u64 h13=(h12^m[13])*PR;
for(int i14=0;i14<NN14;i14++){m[14]=C14[i14];u64 h14=(h13^m[14])*PR;
for(int i15=0;i15<NN15;i15++){m[15]=C15[i15];u64 h15=(h14^m[15])*PR;
for(int i16=0;i16<NN16;i16++){m[16]=C16[i16];u64 h16=(h15^m[16])*PR;
 u64 h=h16; u64 st=h; u64 s1=SM(st), s2=SM(st);
 // j=0 fast check with partial state (lo=s2,hi=s1)
 {u64 lo=s2,hi=s1,xs=lo^hi;int rot=hi>>58;u64 out=(xs>>rot)|(xs<<((64-rot)&63));if(flo[(out>>32)&0xff]!=lowf[0])continue;}
 u64 s3=SM(st), s4=SM(st);
 u128 state=((u128)s1<<64)|s2; u128 inc=((u128)s3<<64)|(s4|1ULL);
 int ok=1; for(int j=0;j<24;j++){u64 lo=(u64)state,hi=(u64)(state>>64),xs=lo^hi;int rot=hi>>58;u64 out=(xs>>rot)|(xs<<((64-rot)&63));if(flo[(out>>32)&0xff]!=lowf[j]){ok=0;break;}state=state*MUL+inc;}
 if(ok){found=1;printf("MATCH m=");for(int t=0;t<17;t++)printf("%02x ",m[t]);printf("seed=%016llx\n",(unsigned long long)h);fflush(stdout);}
}}}}}}}}}}}}}}
}}}
return 0;}
int main(){for(int b=0;b<256;b++)flo[b]=((1<<((2*b)&6))^(1<<((b>>2)&7))^(1<<((b>>5)&7)))&0xf;
 pthread_t th[NT];for(long t=0;t<NT;t++)pthread_create(&th[t],0,work,(void*)t);
 for(int t=0;t<NT;t++)pthread_join(th[t],0); printf("done\n");return 0;}
