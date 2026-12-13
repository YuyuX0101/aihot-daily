/* The orbital sculpture uses local geometry, procedural reflections and a single depth buffer. */
(() => {
  const stage = document.querySelector('.cover,.inner-heading');
  if (!stage) return;
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const scene = document.createElement('div');
  scene.className = 'orbit';
  const canvas = document.createElement('canvas');
  canvas.setAttribute('aria-hidden','true');
  scene.append(canvas);
  stage.prepend(scene);
  function fallback() {
    stage.classList.add('has-orbit');
    scene.classList.add('poster');
    scene.removeAttribute('title');
    stage.querySelector('.orbit-control')?.remove();
  }
  const gl = canvas.getContext('webgl2',{alpha:true,antialias:true,premultipliedAlpha:true});
  if (!gl) return fallback();

  const vertex = `#version 300 es
    precision highp float;
    layout(location=0) in vec3 v;
    layout(location=1) in vec3 normal;
    layout(location=2) in vec2 uv;
    uniform float aspect, time, index, scale, pixel;
    uniform vec2 turn;
    out vec3 P, N;
    out vec2 U;
    out float brightness;
    mat2 rot(float a) {
      float c=cos(a),s=sin(a);
      return mat2(c,s,-s,c);
    }
    vec3 rotate(vec3 p) {
      float t=time*.56;
      if(index==0.) {
        p.xz*=rot(time*.55);
        p.yz*=rot(.42+.22*sin(t));
      } else if(index<4.) {
        float f=index-2.;
        p.xy*=rot(t*(1.1+f*.45)+index);
        p.yz*=rot(.87+f*.11+.46*sin(t*1.5+f*2.5));
        p.xz*=rot(.2+.5*cos(t+index*1.2));
        p.xy*=rot(.68+t*.55+f*1.55);
      } else {
        p.yz*=rot(1.3+.15*sin(t*.37+index*4.));
        p.xy*=rot((index-4.5)*.46+.14*sin(t*.8)-.06);
      }
      float f=index>=4.?.35:1.;
      p.xz*=rot(turn.x*f);
      p.yz*=rot(turn.y*f);
      return p;
    }
    void main(){
      vec3 p=v;
      if(index>=4.) p.xy*=rot(time*(.19+normal.x)+uv.x);
      P=rotate(p);
      N=rotate(normal);
      U=uv;
      float k=6./(6.-P.z);
      gl_Position=vec4(P.xy*scale*vec2(1./aspect,1.),-P.z*.18,1./k);
      gl_PointSize=max(1.,uv.y*pixel*k);
      brightness=(.73+.27*cos(time*1.8+uv.x*13.))*clamp(.82+P.z*.25,.3,1.);
    }`;
  const fragment = `#version 300 es
    precision highp float;
    uniform float time,index,kind;
    uniform vec3 tint;
    in vec3 P,N;
    in vec2 U;
    in float brightness;
    out vec4 color;
    const vec3 ice=vec3(.31,.81,1.);
    const vec3 pearl=vec3(.90,.89,1.);
    float lobe(float x,float w){return exp(-abs(x)*w);}
    vec3 sky(vec3 r) {
      float a=r.x*.52+r.y*.84-.21*r.z;
      float b=r.x*.48-r.y*.53+r.z*.68;
      vec3 c=mix(vec3(.018,.022,.075),tint*.42,pow(abs(a),3.));
      c+=tint*(.79*lobe(a-.3,7.)+.5*lobe(b+.18,9.));
      c+=ice*(.68*lobe(b-.48,9.)+.28*lobe(a+.35,12.));
      c+=pearl*(1.5*lobe(a-.62,31.)+.86*lobe(a+.78,23.)+1.4*lobe(b+.64,40.));
      c+=vec3(.9,.47,1.)*.55*lobe(a-.81,12.);
      return c;
    }
    void main(){
      if(index>=4.) {
        vec3 hue=mix(tint,ice,smoothstep(-1.8,1.6,P.x));
        if(kind==1.){
          float d=length(gl_PointCoord-.5)*2.;
          float alpha=1.-smoothstep(0.,1.,d);
          color=vec4(mix(hue,pearl,alpha),brightness*(alpha+exp(-d*6.)));
        } else {
          color=vec4(hue+.2,brightness*(.16+.36*pow(.5+.5*cos(U.x*6.-time),5.)));
        }
        return;
      }
      vec3 n=normalize(N);
      vec3 view=normalize(vec3(0,0,6)-P);
      vec3 r=reflect(-view,n);
      float nv=clamp(dot(n,view),0.,1.);
      float rim=pow(1.-nv,2.);
      vec3 hue=mix(tint,ice,.5+.5*sin(P.x*3.+P.y*1.6+time*.5));
      vec3 c=sky(r);
      if(index==0.){
        // A glass nucleus with a pulsing illuminated interior.
        float d=length(P.xy)/.455;
        float arc=sin(9.*n.x+4.*n.z+time*1.3+3.*sin(4.*n.y-time));
        c=.22*c+mix(tint,ice,.5+.5*n.x)*(.32+.23*arc+.23*n.y);
        c+=pow(d,3.)*hue*.5+pearl*pow(1.-nv,1.6);
        c+=vec3(.68,.67,1.)*exp(-d*d*(5.3+sin(time*2.)));
        c+=pearl*(1.4*pow(max(0.,dot(n,normalize(vec3(-.4,.62,.66)))),50.)+
          .75*lobe(d-.90,48.)+.75*lobe(d-.988,80.));
      } else {
        float a=U.x, u=U.y;
        float light=.5+.5*sin(a*3.+time*.7);
        float reflection=.5+.5*cos(5.*atan(P.x,P.y)+time*.38+P.z*3.);
        float side=abs(nv);
        c*=.33+.72*reflection;
        c+=hue*(.08+.20*light+.50*rim);
        c+=pearl*(.81*pow(1.-side,6.)+.16*pow(reflection,10.));
        c+=tint*.22*max(0.,dot(n,-normalize(P)));
        // Fine engraving, polished edges and an emissive inlay.
        if (abs(u)<.72) {
          float marks=step(.84,fract(a*19.10))*step(.20,u)*step(u,.63);
          c*=.50+.22*reflection;
          c+=marks*(hue+.24)*(.16+.6*light);
          c+=(.52*hue+.40*pearl)*lobe(u+.31,34.);
          c+=hue*.45*lobe(u+.31,6.);
        }
        c+=pearl*(.52+.34*light)*lobe(abs(u)-.84,15.);
        c+=hue*.7*lobe(abs(u)-1.22,12.);
        c+=pearl*.7*lobe(abs(u)-1.83,17.);
        c+=tint*.17*lobe(abs(u)-1.45,4.);
        c*=.84+.23*P.z;
      }
      color=vec4(c,1.);
    }`;
  function shader(type,source) {
    const s=gl.createShader(type);
    gl.shaderSource(s,source);
    gl.compileShader(s);
    if (!gl.getShaderParameter(s,gl.COMPILE_STATUS)) {
      console.warn(gl.getShaderInfoLog(s));
      return null;
    }
    return s;
  }
  const program=gl.createProgram();
  const vert=shader(gl.VERTEX_SHADER,vertex);
  const frag=shader(gl.FRAGMENT_SHADER,fragment);
  if (!vert || !frag) return fallback();
  gl.attachShader(program,vert);
  gl.attachShader(program,frag);
  gl.linkProgram(program);
  if (!gl.getProgramParameter(program,gl.LINK_STATUS)) return fallback();
  gl.useProgram(program);
  const uniforms=Object.fromEntries(['aspect','time','turn','index','kind','scale','tint','pixel']
    .map(name=>[name,gl.getUniformLocation(program,name)]));
  const tau=Math.PI*2;
  const {sin,cos}=Math;
  const models=[];
  function mesh(id, vertices, mode, indices) {
    const vao=gl.createVertexArray();
    gl.bindVertexArray(vao);
    gl.bindBuffer(gl.ARRAY_BUFFER,gl.createBuffer());
    gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(vertices),gl.STATIC_DRAW);
    [3,3,2].forEach((size,i)=>{
      gl.enableVertexAttribArray(i);
      gl.vertexAttribPointer(i,size,gl.FLOAT,false,32,i*12);
    });
    if (indices){
      gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,gl.createBuffer());
      gl.bufferData(gl.ELEMENT_ARRAY_BUFFER,new Uint16Array(indices),gl.STATIC_DRAW);
    }
    models.push({id,vao,mode,indices:!!indices,count:indices?indices.length:vertices.length/8});
  }
  function surface(id, segments, rows, sample){
    const vertices=[],indices=[];
    for(let i=0;i<=segments;i++){
      for(let j=0;j<=rows;j++){
        sample(vertices,i*tau/segments,j);
        if(i<segments && j<rows){
          const a=i*(rows+1)+j,b=a+rows+1;
          indices.push(a,b,a+1,b,b+1,a+1);
        }
      }
    }
    mesh(id,vertices,gl.TRIANGLES,indices);
  }
  surface(0,96,48,(v,a,j)=>{
    const b=(j/48-.5)*Math.PI;
    const x=cos(a)*cos(b), y=sin(a)*cos(b), z=sin(b);
    v.push(x*.455,y*.455,z*.455,x,y,z,a,b);
  });
  // Revolve a bevelled cross-section. Each ring clears the next at every angle.
  for(let id=1;id<=3;id++){
    const radius=.41+.272*id, width=.071+.019*id, depth=.035+.006*id, bevel=.017;
    const profile=[];
    for(let k=0;k<4;k++) for(let j=0;j<=5;j++){
      const a=(k+j/5)*Math.PI/2, c=cos(a),s=sin(a);
      if(k===2 && j===0) profile.push([-depth,-width+bevel,-1,0,2.12]);
      const u=[.72,1.1,-2.12,-1.1][k]+[.38,1.02,1.02,.38][k]*j/5;
      profile.push([(k===0||k===3?1:-1)*(depth-bevel)+bevel*c,
        (k<2?1:-1)*(width-bevel)+bevel*s,c,s,u]);
    }
    profile.push([depth,width-bevel,1,0,.72]);
    surface(id,240,profile.length-1,(v,a,j)=>{
      const [r,z,c,s,u]=profile[j];
      v.push((radius+r)*cos(a),(radius+r)*sin(a),z,c*cos(a),c*sin(a),s,a,u);
    });
  }
  for(const id of [4,5]){
    const path=[],dust=[],radius=id===4?2.10:1.72;
    for(let i=0;i<360;i++){
      const a=i*tau/360;
      path.push(radius*cos(a),radius*sin(a),0,0,0,0,0,0);
    }
    for(let i=0;i<950;i++){
      const r=radius+(Math.random()-.5)**3*2.1;
      dust.push(r,0,(Math.random()-.5)**3*.66,Math.random()*.12,0,0,Math.random()*tau,1+Math.random()**6*3.6);
    }
    mesh(id,path,gl.LINE_LOOP);
    mesh(id,dust,gl.POINTS);
  }
  stage.classList.add('has-orbit');
  const control=document.createElement('button');
  control.className='orbit-control';
  stage.append(control);
  const palettes=[[.56,.27,1],[.19,.47,1],[.95,.32,.49]];
  const activeLink = document.querySelector('#site-nav .active')?.getAttribute('href') || '';
  let theme=activeLink.includes('/builder/') ? 1 : activeLink.includes('/deals/') ? 2 : 0;
  let hue=[...palettes[theme]],energy=0;
  let x=0,y=0,targetX=0,targetY=0,drag=null;
  let paused=reduced.matches,visible=true,frame=0,last=0,t=0;
  function paint(now){
    frame=0;
    if (!visible || document.hidden || scene.classList.contains('poster') || document.querySelector('dialog[open]')) return;
    if (!paused && now-last < 15) { request(); return; }
    const dt=Math.min((now-last)*.001,.05);
    last=now;
    if (!paused) t+=dt*(1+energy*3);
    energy*=Math.exp(-dt*3.5);
    const k=reduced.matches?1:1-Math.exp(-dt*9);
    x+=(targetX-x)*k;
    y+=(targetY-y)*k;
    hue=hue.map((v,i)=>v+k*(palettes[theme][i]-v));
    gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);
    gl.uniform1f(uniforms.time,t);
    gl.uniform2f(uniforms.turn,x,y);
    gl.uniform3fv(uniforms.tint,hue);
    gl.enable(gl.DEPTH_TEST);
    gl.depthMask(true);
    gl.disable(gl.BLEND);
    for(const m of models){
      if(m.id>=4){
        gl.depthMask(false);
        gl.enable(gl.BLEND);
        gl.blendFuncSeparate(gl.SRC_ALPHA,gl.ONE,gl.ONE,gl.ONE);
      }
      gl.bindVertexArray(m.vao);
      gl.uniform1f(uniforms.index,m.id);
      gl.uniform1f(uniforms.kind,m.mode===gl.POINTS?1:0);
      if(m.indices) gl.drawElements(m.mode,m.count,gl.UNSIGNED_SHORT,0);
      else gl.drawArrays(m.mode,0,m.count);
    }
    gl.depthMask(true);
    if(!paused || Math.abs(targetX-x)+Math.abs(targetY-y)>.002 || hue.some((v,i)=>Math.abs(v-palettes[theme][i])>.002)) request();
  }
  function request(){ if(!frame) frame=requestAnimationFrame(paint); }
  function size(){
    const ratio=Math.min(2, Math.max(1.45,devicePixelRatio));
    canvas.width=Math.round(scene.clientWidth*ratio);
    canvas.height=Math.round(scene.clientHeight*ratio);
    gl.viewport(0,0,canvas.width,canvas.height);
    gl.uniform1f(uniforms.aspect,canvas.width/canvas.height);
    gl.uniform1f(uniforms.scale,.688);
    gl.uniform1f(uniforms.pixel,ratio);
    request();
  }
  function playback(value){
    paused=value;
    const label=paused?'播放 3D 动效':'暂停 3D 动效';
    control.title=label;
    control.setAttribute('aria-label',label);
    control.classList.toggle('paused',paused);
    stage.classList.toggle('still',paused);
    request();
  }
  control.onclick=()=>playback(!paused);
  reduced.addEventListener('change',()=>playback(reduced.matches));
  scene.title = "拖动旋转";
  scene.onpointerdown=e=>{
    if(e.button!==0 || !e.isPrimary) return;
    scene.setPointerCapture(e.pointerId);
    drag=[e.clientX,e.clientY,targetX,targetY];
    scene.classList.add('dragging');
  };
  scene.onpointermove=e=>{
    if(drag){
      targetX=drag[2]+(e.clientX-drag[0])*.012;
      targetY=drag[3]-(e.clientY-drag[1])*.012;
      request();
    } else if(!paused && e.pointerType==='mouse'){
      const rect=scene.getBoundingClientRect();
      targetX=(e.clientX-rect.left-rect.width/2)*.0025;
      targetY=(rect.top+rect.height/2-e.clientY)*.0025;
    }
  };
  scene.onlostpointercapture=()=>{
    drag=null;
    scene.classList.remove('dragging');
    if(!paused) energy=.65;
  };
  scene.onpointerleave=()=>{ if(!drag && !paused) targetX=targetY=0; };
  const tabs=[...document.querySelectorAll('[data-channel]')];
  document.addEventListener('click',e=>{
    if (!e.target.closest('[data-channel],.stats button')) return;
    theme=Math.max(0,tabs.findIndex(b=>b.getAttribute('aria-pressed')==='true'));
    if(!paused) energy=1;
    request();
  });
  new ResizeObserver(size).observe(scene);
  new IntersectionObserver(entries=>{visible=entries[0].isIntersecting;request();}).observe(scene);
  document.addEventListener('visibilitychange',request);
  document.addEventListener('close',request,true);
  canvas.addEventListener('webglcontextlost',fallback);
  size();
  playback(paused);
})();
