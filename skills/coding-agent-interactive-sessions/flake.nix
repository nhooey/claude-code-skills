{
  description = "coding-agent-interactive-sessions: Coding-agent skill — manage live interactive coding-agent sessions across terminal multiplexers (cmux and tmux) and coordinate peers with agentelegraph";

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
      skillName = "coding-agent-interactive-sessions";
      src = ./.;
      # Ship the on-demand harness and multiplexer guides alongside SKILL.md;
      # by default only SKILL.md, references/ and scripts/ are installed.
      extraDirs = [
        "harnesses"
        "multiplexers"
      ];
    };
}
