precision highp float;
uniform bool preview;

float hash(vec2 p) {
    vec3 q=fract(p.xyx*vec3(.1031,.1030,.0973));
    q+=dot(q,q.yzx+33.33);
    return fract((q.x+q.y)*q.z);
}
float noise(float x){
    float i=floor(x);
    return mix(hash(vec2(i,5.)),hash(vec2(i+1.,5.)),smoothstep(0.,1.,fract(x)));
}
float ridge(float x){
    return .5*noise(x)+.27*noise(x*2.3)+.13*noise(x*5.1)+.07*noise(x*13.)+.03*noise(x*36.);
}
void main(){
    if(!preview){
        gl_FragColor=vec4(step(vec2(32.),gl_FragCoord.xy),1.,1.);
        return;
    }
    vec2 uv=gl_FragCoord.xy/vec2(480.,200.);
    vec2 p=(uv-vec2(.68,.54))*vec2(2.4,1.);
    float r=length(p);
    vec3 col=mix(vec3(1.,.43,.30),vec3(.06,.08,.22),smoothstep(.19,.95,uv.y));
    col+=vec3(.31,.13,.12)*exp(-4.*r);
    col+=step(.995,hash(floor(gl_FragCoord.xy)))*smoothstep(.45,1.,uv.y)*.7;
    float sun=1.-smoothstep(.227,.233,r);
    if(p.y<0. && fract(p.y*28.)< -p.y*2.1) sun=0.;
    col=mix(col,mix(vec3(1.,.32,.37),vec3(1.,.96,.65),smoothstep(-.16,.22,p.y)),sun);
    for(int i=0;i<5;i++){
        float k=float(i);
        float x=uv.x*(7.+k*1.3)+k*91.;
        float h=.43-.084*k+.43*(ridge(x)-.5)+.25*abs(p.x);
        vec3 rock=mix(vec3(.43,.20,.39),vec3(.02,.07,.13),k*.25);
        rock+=vec3(.07,.12,.16)*exp(-14.*abs(h-uv.y));
        col=mix(col,rock,smoothstep(-.004,.004,h-uv.y));
    }
    gl_FragColor=vec4(col,1.);
}
