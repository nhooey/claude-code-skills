{
  description = "coding-agent-plugin-authoring: Coding-agent skill — lay out, build, test and ship a Claude Code plugin with agent-plugins-nixpkgs' claudePlugin flake module";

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
      skillName = "coding-agent-plugin-authoring";
      src = ./.;
    };
}
