{
  description = "coding-agent-session-build-limits: Coding-agent skill — a SessionStart hook that gives every Claude Code session a fixed share of the machine for make, Cargo, pytest, the JVM, Go, npm, uv, CMake, .NET, Swift and Gradle";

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
      skillName = "coding-agent-session-build-limits";
      src = ./.;
    };
}
