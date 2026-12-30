precision highp float;
uniform vec2 sun;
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
    return .48*noise(x)+.27*noise(x*2.3)+.14*noise(x*5.1)+.07*noise(x*13.)+.04*noise(x*36.);
}
void main(){
    vec2 uv=gl_FragCoord.xy/vec2(480.,288.);
    vec2 p=(uv-sun)*vec2(480./288.,1.);
    float daylight=smoothstep(.14,.82,sun.y);
    vec3 sky=mix(vec3(.022,.04,.14),vec3(.09,.29,.49),daylight);
    vec3 horizon=mix(vec3(.27,.16,.41),vec3(1.,.59,.35),daylight);
    vec3 col=mix(horizon,sky,smoothstep(.23,1.,uv.y));
    col+=vec3(.46,.22,.09)*exp(-3.9*length(p))*(.55+daylight);
    col+=step(.996,hash(floor(gl_FragCoord.xy)))*smoothstep(.38,1.,uv.y)*(.78-.6*daylight);
    vec3 disc=mix(vec3(1.,.36,.26),vec3(1.,.98,.75),smoothstep(-.18,.1,p.y));
    col=mix(col,disc,1.-smoothstep(.149,.154,length(p)));
    for(int i=0;i<5;i++){
        float k=float(i);
        float x=uv.x*(7.+k*1.3)+k*91.+(sun.x-.5)*k*.27;
        float h=.43-.079*k+.39*(ridge(x)-.5)+.25*abs(uv.x-.5);
        vec3 rock=mix(vec3(.36,.22,.39),vec3(.015,.045,.115),k*.25);
        rock+=vec3(.13,.11,.13)*exp(-15.*abs(h-uv.y))*daylight;
        col=mix(col,rock,smoothstep(-.004,.004,h-uv.y));
    }
    gl_FragColor=vec4(col,1.);
}
