// GuinalzID · FT-002 · impedir disparos fora do push protegido
module.exports = ({ args }) => {
  if (args.length === 1 && args[0] === "--check") return;
  const env = process.env;
  if (args.length || env.GITHUB_ACTIONS !== "true" || env.GITHUB_EVENT_NAME !== "push" ||
      env.GITHUB_REF_PROTECTED !== "true" || !env.ORIGIN_TOKEN || !env.MIRROR_TOKEN)
    throw Error("Publicação exige push protegido no Actions e credenciais do par.");
};
