{
  description = "coding-agent-orchestrating-multi-repo-plans: Orchestrate multi-repository declarative plan graphs across live interactive cmux sessions over agentelegraph with readiness checks, wave planning, and merge gates";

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
      skillName = "coding-agent-orchestrating-multi-repo-plans";
      src = ./.;
    };
}
