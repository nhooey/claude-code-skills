{
  description = "coding-agent-headless-in-checkout: Coding-agent skill — run a prompt as a headless coding-agent session inside one git checkout, with its own skills and Nix environment, and fan it out across many";

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";
    agent-skills-nix = {
      url = "github:nhooey/agent-skills-nix";
      inputs.nixpkgs.follows = "nixpkgs";
    };
  };

  outputs =
    { nixpkgs, agent-skills-nix, ... }:
    agent-skills-nix.lib.mkSkillFlake {
      inherit nixpkgs;
      source = import ../../source.nix;
      skillName = "coding-agent-headless-in-checkout";
      src = ./.;
    };
}
