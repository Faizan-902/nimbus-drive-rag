// A glass sphere rendered with camera rays. The shader traces a refracted ray
// from the front surface to the back, through a folded layer of colored glass.
(() => {
  const orb = document.getElementById("orb");
  const canvas = orb.querySelector("canvas");
  const gl = canvas.getContext("webgl2", {
    alpha: true,
    antialias: false,
    depth: false,
    stencil: false,
    powerPreference: "low-power",
  });
  if (!gl) return;
  const vertex = `#version 300 es
  out vec2 screen;
  void main(){
    vec2 corner=vec2((gl_VertexID<<1)&2,gl_VertexID&2);
    screen=corner*2.-1.;
    gl_Position=vec4(screen,0.,1.);
  }`;
  const fragment = `#version 300 es
  precision highp float;
  in vec2 screen;
  out vec4 color;
  uniform vec2 rotation;
  uniform float night;
  uniform float activity;
  mat2 spin(float a){
    float c=cos(a),s=sin(a);
    return mat2(c,s,-s,c);
  }
  vec3 local(vec3 p){
    p.yz=spin(rotation.y)*p.yz;
    p.xz=spin(rotation.x)*p.xz;
    return p;
  }
  float fold(vec3 p){
    p.xy=spin(.62*p.z+.28+.46*activity*sin(3.*p.z))*p.xy;
    return p.y+.34*sin(3.6*p.x+1.9*p.z)+.12*sin(4.5*p.z-2.*p.y)+.13*p.x;
  }
  vec3 opal(float t){
    vec3 pigment=mix(vec3(.19,.12,.81),vec3(.38,.65,1.),.5+.5*sin(5.8*t));
    pigment=mix(pigment,vec3(.76,.43,1.),smoothstep(.08,.94,cos(4.7*t+1.9)));
    return mix(pigment,vec3(.45,.99,1.),pow(.5+.5*sin(6.*t-1.1),4.));
  }
  float softbox(vec3 ray,vec3 dir,float spread){
    return pow(max(dot(ray,normalize(dir)),0.),spread);
  }
  void main(){
    // Perspective camera at z=4, looking at a unit sphere.
    float edge=length(screen);
    float alpha=1.-smoothstep(.91-fwidth(edge),.91,edge);
    if(alpha==0.){color=vec4(0.);return;}
    vec3 eye=vec3(0.,0.,4.);
    vec3 ray=normalize(vec3(screen,-.91*sqrt(15.)));
    float b=dot(eye,ray);
    vec3 N=normalize(eye+ray*(-b-sqrt(max(0.,b*b-15.))));
    vec3 glass=refract(ray,N,1./1.46);
    vec3 back=N-2.*dot(glass,N)*glass;
    vec3 p=local(N);
    float f=fold(p);
    float rear=fold(local(back));
    float grazing=1.-max(0.,-dot(N,ray));
    vec3 col=mix(opal(rear+.45),opal(f),.61);
    // Inner flowing bands, sampled in object space along the light path.
    for(int i=0;i<6;i++){
      float t=float(i)/6.;
      float layer=fold(local(mix(back,N,t)));
      col=mix(col,opal(t+.17*layer),.68*exp(-16.*abs(layer)));
    }
    float wave=sin(5.6*f+.75*rear);
    col*=.70+.29*smoothstep(-.65,.83,wave);
    col+=vec3(.6,.52,.78)*pow(.5+.5*wave,7.)*.76;
    col+=vec3(.5,.8,1.)*.39*exp(-54.*abs(f+.03));
    // Narrow pearl striations wrap around the curved surface.
    float phase=100.*f;
    col+=.055*cos(phase)*(1.-smoothstep(.3,2.8,fwidth(phase)));
    vec3 reflection=reflect(ray,N);
    col+=vec3(.19,.22,.32)*smoothstep(.02,.95,reflection.y);
    col+=vec3(.84,.96,1.)*softbox(reflection,vec3(-.63,.79,.25),43.);
    col+=vec3(.9,.82,1.)*softbox(reflection,vec3(.8,.2,-.6),39.);
    col+=vec3(.63,.45,.74)*softbox(reflection,vec3(.27,-1.,-.37),15.);
    col=mix(col,vec3(.88,.96,1.),.68*pow(grazing,2.5));
    col+=vec3(.15,.21,.31)*pow(grazing,6.);
    // Roll off specular highlights so the silhouette stays legible on white.
    vec3 peak=max(col-.80,0.);
    col=min(col,vec3(.80))+.20*(1.-exp(-5.*peak));
    col=mix(col,col.brg,.14*activity);
    col+=vec3(.025,.11,.14)*activity;
    col*=1.-night*.075;
    color=vec4(clamp(col,0.,1.)*alpha,alpha);
  }`;
  function compile(type, source) {
    const shader = gl.createShader(type);
    gl.shaderSource(shader, source);
    gl.compileShader(shader);
    if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS))
      throw new Error(gl.getShaderInfoLog(shader));
    return shader;
  }
  let rotation,
    night,
    activity,
    ready = false;
  function init() {
    try {
      const program = gl.createProgram();
      for (const shader of [
        compile(gl.VERTEX_SHADER, vertex),
        compile(gl.FRAGMENT_SHADER, fragment),
      ]) {
        gl.attachShader(program, shader);
        gl.deleteShader(shader);
      }
      gl.linkProgram(program);
      if (!gl.getProgramParameter(program, gl.LINK_STATUS))
        throw new Error(gl.getProgramInfoLog(program));
      gl.useProgram(program);
      rotation = gl.getUniformLocation(program, "rotation");
      night = gl.getUniformLocation(program, "night");
      activity = gl.getUniformLocation(program, "activity");
      ready = true;
      orb.dataset.render = "webgl";
      orb.disabled = false;
      update();
    } catch (error) {
      console.warn("Nimbus is using the static logo.", error);
      fallback();
    }
  }
  const reduced = matchMedia("(prefers-reduced-motion: reduce)");
  let paused = reduced.matches,
    visible = false,
    frame = 0,
    last = 0;
  let yaw = 0.45,
    pitch = -0.15,
    drag = null;
  // A key or paste adds a little angular momentum. Only timing is used.
  let impulse = 0,
    phase = 0;
  document.getElementById("query").addEventListener("input", () => {
    if (!paused && orb.dataset.state === "typing")
      impulse = Math.min(1, impulse + 0.55);
  });
  function render() {
    const pixels = Math.min(
      340,
      Math.ceil(canvas.clientWidth * Math.min(2.5, devicePixelRatio * 1.5)),
    );
    if (!pixels || !ready) return;
    if (canvas.width !== pixels || canvas.height !== pixels) {
      canvas.width = pixels;
      canvas.height = pixels;
      gl.viewport(0, 0, pixels, pixels);
    }
    gl.uniform2f(rotation, yaw, pitch);
    gl.uniform1f(
      activity,
      orb.dataset.state === "generating"
        ? 0.74 + 0.24 * Math.sin(phase)
        : impulse,
    );
    gl.uniform1f(
      night,
      document.documentElement.dataset.theme === "dark" ? 1 : 0,
    );
    gl.drawArrays(gl.TRIANGLES, 0, 3);
  }
  function tick(now) {
    if (now - last >= 1000 / 30 - 1) {
      const dt = Math.min(60, now - last) / 1000;
      const generating = orb.dataset.state === "generating";
      impulse =
        orb.dataset.state === "typing" ? impulse * Math.exp(-dt * 5) : 0;
      phase += dt * 3.7;
      yaw +=
        dt * (generating ? 1.85 + 0.4 * Math.sin(phase) : 0.28 + 2.5 * impulse);
      last = now;
      render();
    }
    frame = requestAnimationFrame(tick);
  }
  function update() {
    cancelAnimationFrame(frame);
    frame = 0;
    if (!ready) return;
    orb.classList.toggle("paused", paused);
    if (paused) impulse = 0;
    const hint = (paused ? "Play" : "Pause") + " 3D rotation";
    orb.title = hint + " · Drag or use arrow keys to rotate";
    orb.setAttribute("aria-label", hint);
    if (!visible || document.hidden) return;
    render();
    if (!paused && !drag) {
      last = performance.now();
      frame = requestAnimationFrame(tick);
    }
  }
  function fallback() {
    ready = false;
    drag = null;
    cancelAnimationFrame(frame);
    orb.disabled = true;
    delete orb.dataset.render;
    orb.removeAttribute("title");
    orb.setAttribute("aria-label", "Nimbus");
  }
  canvas.addEventListener("webglcontextlost", (e) => {
    e.preventDefault();
    fallback();
  });
  canvas.addEventListener("webglcontextrestored", init);
  new IntersectionObserver(([entry]) => {
    visible = entry.isIntersecting;
    update();
  }).observe(orb);
  new ResizeObserver(update).observe(orb);
  new MutationObserver(update).observe(document.documentElement, {
    attributes: true,
    attributeFilter: ["data-theme"],
  });
  document.addEventListener("visibilitychange", update);
  reduced.addEventListener("change", () => {
    paused = reduced.matches;
    update();
  });
  let moved = false;
  orb.onpointerdown = (e) => {
    if (drag || e.button !== 0) return;
    moved = false;
    drag = { id: e.pointerId, x: e.clientX, y: e.clientY, yaw, pitch };
    orb.setPointerCapture(e.pointerId);
    update();
  };
  orb.onpointermove = (e) => {
    if (drag?.id !== e.pointerId) return;
    const x = e.clientX - drag.x,
      y = e.clientY - drag.y;
    moved ||= Math.hypot(x, y) > 3;
    if (moved) {
      yaw = drag.yaw + x * 0.022;
      pitch = drag.pitch + y * 0.022;
      render();
    }
  };
  orb.onlostpointercapture = (e) => {
    if (e.pointerId === drag?.id) {
      drag = null;
      update();
    }
  };
  orb.onclick = (e) => {
    if (moved && e.detail) return;
    paused = !paused;
    update();
  };
  orb.onkeydown = (e) => {
    const step = {
      ArrowLeft: [-0.27, 0],
      ArrowRight: [0.27, 0],
      ArrowUp: [0, -0.27],
      ArrowDown: [0, 0.27],
    }[e.key];
    if (!step) return;
    e.preventDefault();
    yaw += step[0];
    pitch += step[1];
    update();
  };
  init();
})();
